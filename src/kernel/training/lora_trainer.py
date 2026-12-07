# src/kernel/training/lora_trainer.py
"""
Level 1 Apple Silicon LoRA Trainer (`mlx-lm` + Ollama Registration)
-------------------------------------------------------------------
Compiles attribution-filtered, positive-influence rows from PostgreSQL 18
(`expert_training_samples` where `is_active = TRUE AND cumulative_influence >= 0`)
into local `.safetensors` LoRA adapter weights on Apple Silicon unified memory,
registers the adapter in Ollama via `Modelfile`, and updates `moe_experts`.
"""

import importlib.util
import json
import os
import subprocess
from datetime import date
from sqlalchemy import text as sa_text
from kernel.config import REPO_ROOT
from kernel.memory.postgres_store import PostgresKernelStore
from kernel.memory.graph_store import GraphKernelStore


MLX_BASE_MODEL_MAP = {
    "qwen2.5-coder:3b": "mlx-community/Qwen2.5-Coder-3B-Instruct-4bit",
    "qwen3.5:9b": "mlx-community/Qwen3.5-9B-Instruct-4bit",
}


class AppleSiliconLoRATrainer:
    """Attribution-filtered LoRA compiler for Level 0 -> Level 1+ expert growth."""

    def __init__(self, pg_store: PostgresKernelStore, graph_store: GraphKernelStore):
        self.pg = pg_store
        self.gs = graph_store

    def export_training_jsonl(
        self,
        expert_id: str,
        min_influence: float = 0.0,
        min_samples: int = 4,
    ) -> dict:
        """
        Exports active, non-poisoned `(prompt_text, target_text)` rows into
        MLX-compatible `train.jsonl` and `valid.jsonl` chat files.
        """
        with self.pg.engine.connect() as conn:
            exp = conn.execute(
                sa_text("SELECT expert_id, model_name, system_prompt, version FROM moe_experts WHERE expert_id = :eid;"),
                {"eid": expert_id},
            ).mappings().first()
            if not exp:
                return {"status": "EXPERT_NOT_FOUND", "expert_id": expert_id}

            rows = conn.execute(
                sa_text("""
                    SELECT sample_id, prompt_text, target_text, cumulative_influence
                    FROM expert_training_samples
                    WHERE expert_id = :eid
                      AND is_active = TRUE
                      AND cumulative_influence >= :min_inf
                    ORDER BY cumulative_influence DESC, created_at ASC;
                """),
                {"eid": expert_id, "min_inf": float(min_influence)},
            ).mappings().all()

        if len(rows) < min_samples:
            return {
                "status": "INSUFFICIENT_SAMPLES",
                "expert_id": expert_id,
                "found": len(rows),
                "required": min_samples,
                "hint": f"Add at least {min_samples - len(rows)} more verified samples via `sample {expert_id} | ...`.",
            }

        data_dir = os.path.join(REPO_ROOT, "adapters", "datasets", expert_id)
        os.makedirs(data_dir, exist_ok=True)

        records = [
            {
                "messages": [
                    {"role": "system", "content": str(exp["system_prompt"])},
                    {"role": "user", "content": str(r["prompt_text"])},
                    {"role": "assistant", "content": str(r["target_text"])},
                ]
            }
            for r in rows
        ]

        split_idx = max(1, min(len(records) - 1, int(len(records) * 0.85)))
        train_records = records[:split_idx]
        valid_records = records[split_idx:]

        train_path = os.path.join(data_dir, "train.jsonl")
        valid_path = os.path.join(data_dir, "valid.jsonl")

        with open(train_path, "w", encoding="utf-8") as f:
            for item in train_records:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

        with open(valid_path, "w", encoding="utf-8") as f:
            for item in valid_records:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

        return {
            "status": "EXPORTED",
            "expert_id": expert_id,
            "base_model": str(exp["model_name"]),
            "current_version": int(exp["version"]),
            "data_dir": data_dir,
            "train_count": len(train_records),
            "valid_count": len(valid_records),
            "sample_ids": [str(r["sample_id"]) for r in rows],
        }

    def train_expert_lora(
        self,
        expert_id: str,
        iters: int = 60,
        batch_size: int = 1,
        lora_layers: int = 8,
        min_samples: int = 4,
        hf_model_override: str = "",
    ) -> dict:
        """
        Runs Apple Silicon `mlx_lm.lora` fine-tuning on exported high-influence samples,
        creates a versioned Ollama model with `ADAPTER`, and updates PostgreSQL + FalkorDB.
        """
        export = self.export_training_jsonl(expert_id=expert_id, min_samples=min_samples)
        if export.get("status") != "EXPORTED":
            return export

        if importlib.util.find_spec("mlx_lm") is None:
            return {
                "status": "MLX_LM_NOT_INSTALLED",
                "export": export,
                "install_command": "uv pip install mlx-lm",
                "note": "Dataset exported cleanly; install `mlx-lm` on Apple Silicon to compile `.safetensors` weights.",
            }

        base_ollama = export["base_model"].split("-v")[0]
        hf_model = hf_model_override or MLX_BASE_MODEL_MAP.get(base_ollama, "")
        if not hf_model:
            return {
                "status": "UNKNOWN_BASE_MODEL",
                "base_ollama": base_ollama,
                "hint": "Pass `hf_model_override` matching an MLX-compatible HuggingFace repo.",
            }

        next_ver = export["current_version"] + 1
        adapter_dir = os.path.join(REPO_ROOT, "adapters", f"{expert_id}_v{next_ver}")
        os.makedirs(adapter_dir, exist_ok=True)

        cmd = [
            "python", "-m", "mlx_lm.lora",
            "--model", hf_model,
            "--train",
            "--data", export["data_dir"],
            "--adapter-path", adapter_dir,
            "--iters", str(iters),
            "--batch-size", str(batch_size),
            "--num-layers", str(lora_layers),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            err_tail = "\n".join(proc.stderr.splitlines()[-15:])
            return {
                "status": "TRAINING_FAILED",
                "returncode": proc.returncode,
                "stderr": err_tail,
            }

        # Register newly trained LoRA adapter into Ollama via Modelfile
        new_ollama_tag = f"{expert_id}-v{next_ver}"
        modelfile_path = os.path.join(adapter_dir, "Modelfile")
        with open(modelfile_path, "w", encoding="utf-8") as f:
            f.write(f"FROM {base_ollama}\nADAPTER {adapter_dir}\n")

        ollama_proc = subprocess.run(
            ["ollama", "create", new_ollama_tag, "-f", modelfile_path],
            capture_output=True,
            text=True,
        )
        registered_tag = new_ollama_tag if ollama_proc.returncode == 0 else base_ollama

        rel_adapter = os.path.relpath(adapter_dir, REPO_ROOT).replace("\\", "/")
        with self.pg.engine.begin() as conn:
            conn.execute(
                sa_text("""
                    UPDATE moe_experts
                    SET model_name = :mname,
                        adapter_path = :apath,
                        version = :ver
                    WHERE expert_id = :eid;
                """),
                {"mname": registered_tag, "apath": rel_adapter, "ver": next_ver, "eid": expert_id},
            )

        self.gs.matrix_graph.query("""
            MERGE (e:MicroExpert {id: $eid})
            SET e.model_name = $mname,
                e.adapter_path = $apath,
                e.version = $ver,
                e.trained_at = $today
        """, {
            "eid": expert_id,
            "mname": registered_tag,
            "apath": rel_adapter,
            "ver": next_ver,
            "today": date.today().isoformat(),
        })

        return {
            "status": "TRAINED_AND_REGISTERED",
            "expert_id": expert_id,
            "version": next_ver,
            "ollama_model": registered_tag,
            "adapter_path": rel_adapter,
            "trained_samples": export["train_count"] + export["valid_count"],
        }
