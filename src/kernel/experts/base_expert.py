from kernel.config import OLLAMA_CLIENT
# src/kernel/experts/base_expert.py
import json
import re
import sys
import time
import ollama
from sqlalchemy import text as sa_text
from kernel.memory.postgres_store import embed_doc_text


class BaseMicroExpert:
    """
    Shared foundation for all Level 0 and Level 1+ Micro-Experts.
    Loads its live definition, model tier, and top-k training exemplars directly from PostgreSQL 18.
    """

    def __init__(self, expert_id: str, pg_store, graph_store, verifier):
        self.expert_id = expert_id
        self.pg = pg_store
        self.gs = graph_store
        self.verifier = verifier
        self.memory_context = ""

    def get_profile(self) -> dict:
        with self.pg.engine.connect() as conn:
            row = conn.execute(
                sa_text("""
                    SELECT expert_id, level, display_name, model_name, description, system_prompt, adapter_path, version
                    FROM moe_experts WHERE expert_id = :eid
                """),
                {"eid": self.expert_id},
            ).fetchone()
        if not row:
            raise ValueError(f"Expert '{self.expert_id}' is not registered in moe_experts.")
        return {
            "expert_id": row[0],
            "level": int(row[1]),
            "display_name": row[2],
            "model_name": row[3],
            "description": row[4],
            "system_prompt": row[5],
            "adapter_path": row[6],
            "version": int(row[7]),
        }

    def fetch_relevant_exemplars(self, query_text: str, limit: int = 3) -> list[dict]:
        """Retrieves the closest active training samples for this expert via pgvector."""
        q_vec = embed_doc_text(query_text)
        vec_str = f"[{','.join(map(str, q_vec))}]"
        with self.pg.engine.connect() as conn:
            rows = conn.execute(
                sa_text("""
                    SELECT sample_id, prompt_text, target_text, cumulative_influence,
                           1 - (sample_embedding <=> CAST(:vec AS vector)) AS similarity
                    FROM expert_training_samples
                    WHERE expert_id = :eid AND is_active = TRUE
                    ORDER BY sample_embedding <=> CAST(:vec AS vector) ASC
                    LIMIT :lim;
                """),
                {"eid": self.expert_id, "vec": vec_str, "lim": limit},
            ).fetchall()
        return [
            {
                "sample_id": r[0],
                "prompt_text": r[1],
                "target_text": r[2],
                "cumulative_influence": round(float(r[3]), 4),
                "similarity": round(float(r[4]), 4),
            }
            for r in rows
        ]

    def generate(self, prompt: str, temperature: float = 0.15, think: bool = True) -> str:
        import importlib.util
        import os
        import subprocess
        from kernel.config import REPO_ROOT
        from kernel.training.lora_trainer import MLX_BASE_MODEL_MAP

        profile = self.get_profile()
        if getattr(self, "memory_context", ""):
            prompt = f"{self.memory_context}\n\n{prompt}"
        adapter_rel = profile.get("adapter_path")
        if adapter_rel and importlib.util.find_spec("mlx_lm") is not None:
            adapter_abs = os.path.join(REPO_ROOT, adapter_rel)
            base_ollama = profile["model_name"].split("-v")[0]
            base_hf = MLX_BASE_MODEL_MAP.get(base_ollama, "")
            # If model_name was already updated to e.g. 'query_architect-v3', infer base from expert tier/adapters
            if not base_hf and os.path.isfile(os.path.join(adapter_abs, "Modelfile")):
                with open(os.path.join(adapter_abs, "Modelfile"), "r", encoding="utf-8") as mf:
                    first_line = mf.readline().strip()
                    if first_line.startswith("FROM "):
                        base_hf = MLX_BASE_MODEL_MAP.get(first_line[5:].strip(), "")
            if not base_hf:
                base_hf = MLX_BASE_MODEL_MAP["qwen3.5:9b"] if "9b" in profile["model_name"] else MLX_BASE_MODEL_MAP["qwen2.5-coder:3b"]
            if os.path.isdir(adapter_abs) and base_hf:
                full_prompt = prompt if prompt.startswith(profile["system_prompt"]) else f"{profile['system_prompt']}\n\n{prompt}"
                proc = subprocess.run(
                    [
                        "python", "-m", "mlx_lm.generate",
                        "--model", base_hf,
                        "--adapter-path", adapter_abs,
                        "--prompt", full_prompt,
                        "--max-tokens", "512",
                    ],
                    capture_output=True,
                    text=True,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    # Extract generated text between MLX's '==========' delimiters
                    parts = proc.stdout.split("==========")
                    return parts[1].strip() if len(parts) >= 3 else proc.stdout.strip()

        max_thinking_tokens = 1500
        max_seconds = 60.0
        t0 = time.monotonic()

        supports_think = think and ("3b" not in profile["model_name"].lower())
        stream = OLLAMA_CLIENT.generate(
            model=profile["model_name"],
            prompt=prompt,
            stream=True,
            think=supports_think,
            options={
                "temperature": temperature,
                "num_ctx": 8192,
                "num_predict": 2560,
            },
        )

        thinking_chunks: list[str] = []
        response_chunks: list[str] = []
        started_thinking = False

        for chunk in stream:
            t_tok = (chunk.get("thinking", "") if isinstance(chunk, dict) else getattr(chunk, "thinking", "")) or ""
            r_tok = (chunk.get("response", "") if isinstance(chunk, dict) else getattr(chunk, "response", "")) or ""

            if t_tok:
                if not started_thinking:
                    sys.stderr.write(f"\n\033[2m💭 [{profile['display_name']} thinking...]\n")
                    started_thinking = True
                sys.stderr.write(t_tok)
                sys.stderr.flush()
                thinking_chunks.append(t_tok)

                if len(thinking_chunks) >= max_thinking_tokens or (time.monotonic() - t0) > max_seconds:
                    sys.stderr.write("\n⚠️ [Thinking budget reached — stopping runaway loop]\033[0m\n")
                    sys.stderr.flush()
                    stream.close()
                    break

            if r_tok:
                if started_thinking:
                    sys.stderr.write("\033[0m\n\n")
                    sys.stderr.flush()
                    started_thinking = False
                response_chunks.append(r_tok)

        if started_thinking:
            sys.stderr.write("\033[0m\n")
            sys.stderr.flush()

        raw = "".join(response_chunks)
        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
        if not cleaned and thinking_chunks:
            fallback = OLLAMA_CLIENT.generate(
                model=profile["model_name"],
                prompt=f"{prompt}\n\n[Output your final response directly and concisely.]",
                stream=False,
                think=False,
                options={"temperature": temperature, "num_ctx": 8192, "num_predict": 512},
            )
            cleaned = fallback.get("response", "").strip()
        return cleaned if cleaned else raw.strip()


    @staticmethod
    def extract_json(raw_text: str) -> dict:
        if not raw_text:
            return {}
        match = re.search(r"```json\s*(\{.*\})\s*```", raw_text, re.DOTALL)
        candidate = match.group(1) if match else raw_text
        if not match:
            b_match = re.search(r"(\{.*\})", raw_text, re.DOTALL)
            candidate = b_match.group(1) if b_match else raw_text
        try:
            return json.loads(candidate.strip())
        except json.JSONDecodeError:
            try:
                return json.loads(candidate.strip().replace("\n", " "))
            except Exception:
                return {}
