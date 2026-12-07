from kernel.memory.doc_loader import KernelDocLoader
# src/kernel/experts/orchestrator.py
import json
import uuid
from sqlalchemy import text as sa_text
from kernel.config import KernelManifest
from kernel.memory.postgres_store import PostgresKernelStore, embed_doc_text
from kernel.memory.graph_store import GraphKernelStore
from kernel.verifier import DeterministicVerifier
from .base_expert import BaseMicroExpert
from .code_expert import CodeExpert
from .explainer_expert import ExplainerExpert
from .teacher_expert import TeacherExpert
from .growth_expert import GrowthAttributionExpert
from kernel.memory.goal_matrix import KernelGoalMatrix
from kernel.training.lora_trainer import AppleSiliconLoRATrainer
from .research_librarian import ResearchLibrarianExpert
from .feynman_simplifier import FeynmanSimplifierExpert
from .quiz_expert import QuizExpert

class KernelOrchestrator(BaseMicroExpert):
    """
    Level 0 Master Gating Orchestrator (qwen2.5-coder:3b):
    - Routes queries dynamically across all Level 0 AND newly grown Level 1+ experts
      via PostgreSQL 18 pgvector similarity + LLM intent gating
    - Exposes `inspect_self()` so the system knows its complete code, doc, expert,
      and benchmark state
    - Automatically runs post-turn Data Attribution via GrowthAttributionExpert
    """

    def __init__(self):
        pg = PostgresKernelStore()
        pg.initialize_schema()
        pg.seed_level0_experts()

        gs = GraphKernelStore()
        verifier = DeterministicVerifier()
        super().__init__("orchestrator", pg, gs, verifier)
        self.last_turn = None
        self.doc_loader = KernelDocLoader(gs)
        self.goals = KernelGoalMatrix(gs)
        self.goals.initialize_pillars()
        self.trainer = AppleSiliconLoRATrainer(pg, gs)
        self.pending_clarification = None
        self.session_id = f"sess_{uuid.uuid4().hex[:8]}"
        self.session_history: list[dict] = []  # Short-term working memory (last 12 turns)
        self.rolling_summary: str = ""         # Compressed memory of evicted turns
        self.pending_clarification = None
        
        self.experts = {
            "code_expert": CodeExpert(pg, gs, verifier),
            "explainer_expert": ExplainerExpert(pg, gs, verifier),
            "teacher_expert": TeacherExpert(pg, gs, verifier),
            "quiz_expert": QuizExpert(pg, gs, verifier),
            "growth_expert": GrowthAttributionExpert(pg, gs, verifier),
            "research_librarian": ResearchLibrarianExpert(pg, gs, verifier, doc_loader=self.doc_loader),
            "feynman_simplifier": FeynmanSimplifierExpert(pg, gs, verifier),
        }
        self.experts["teacher_expert"].goals = self.goals
        self.experts["teacher_expert"].librarian = self.experts["research_librarian"]
        self.experts["teacher_expert"].simplifier = self.experts["feynman_simplifier"]

    def gate_select_expert(self, objective: str) -> dict:
        """Data-driven Hybrid Gate: combines pgvector centroids + stored routing exemplars."""
        q_vec = embed_doc_text(objective)
        vec_str = f"[{','.join(map(str, q_vec))}]"

        with self.pg.engine.connect() as conn:
            rows = conn.execute(
                sa_text("""
                    SELECT expert_id, level, display_name, model_name, description,
                           1 - (routing_centroid <=> CAST(:vec AS vector)) AS gate_score
                    FROM moe_experts
                    WHERE expert_id != 'orchestrator'
                    ORDER BY routing_centroid <=> CAST(:vec AS vector) ASC;
                """),
                {"vec": vec_str},
            ).mappings().all()

        # Pull nearest human-curated routing exemplars from PostgreSQL 18
        exemplars = self.fetch_relevant_exemplars(objective, limit=4)
        ex_votes: dict[str, float] = {}
        for ex in exemplars:
            if ex["similarity"] >= 0.72:
                target_eid = ex["target_text"].strip()
                ex_votes[target_eid] = ex_votes.get(target_eid, 0.0) + (0.15 * ex["similarity"])

        scored = []
        for r in rows:
            eid = r["expert_id"]
            sim = float(r["gate_score"]) + ex_votes.get(eid, 0.0)
            scored.append({
                "expert_id": eid,
                "level": int(r["level"]),
                "display_name": r["display_name"],
                "model_name": r["model_name"],
                "description": r["description"],
                "gate_score": round(sim, 4),
            })

        scored.sort(key=lambda x: x["gate_score"], reverse=True)
        return scored

    def inspect_self(self) -> dict:
        """Complete live self-awareness report across Postgres 18 and FalkorDB."""
        with self.pg.engine.connect() as conn:
            exp_rows = conn.execute(
                sa_text("""
                    SELECT e.expert_id, e.level, e.display_name, e.model_name, e.version,
                           COUNT(s.sample_id) AS samples,
                           COALESCE(SUM(s.cumulative_influence), 0.0) AS net_influence
                    FROM moe_experts e
                    LEFT JOIN expert_training_samples s ON e.expert_id = s.expert_id AND s.is_active = TRUE
                    GROUP BY e.expert_id, e.level, e.display_name, e.model_name, e.version
                    ORDER BY e.level ASC, e.expert_id ASC;
                """)
            ).fetchall()

            bench_rows = conn.execute(
                sa_text("""
                    SELECT benchmark_name, expert_id, passed, score
                    FROM benchmark_runs
                    ORDER BY created_at DESC LIMIT 6;
                """)
            ).fetchall()

        c_res = self.gs.code_graph.query("MATCH (f:File) OPTIONAL MATCH (f)-[:CONTAINS]->(m:Method) OPTIONAL MATCH (m)-[:DOCUMENTED_BY]->(b:DocReference) RETURN count(DISTINCT f), count(DISTINCT m), count(DISTINCT b)")
        c_stats = c_res.result_set[0] if c_res.result_set else [0, 0, 0]

        return {
            "manifest": KernelManifest().to_dict(),
            "graph_telemetry": {
                "indexed_files": int(c_stats[0]),
                "indexed_methods": int(c_stats[1]),
                "code_doc_bridges": int(c_stats[2]),
            },
            "experts": [
                {
                    "expert_id": r[0],
                    "level": int(r[1]),
                    "name": r[2],
                    "model": r[3],
                    "version": int(r[4]),
                    "training_samples": int(r[5]),
                    "net_influence": round(float(r[6]), 4),
                }
                for r in exp_rows
            ],
            "recent_benchmarks": [
                {"benchmark": r[0], "expert": r[1], "passed": bool(r[2]), "score": float(r[3])}
                for r in bench_rows
            ],
            "expert_bkt_skills": self.goals.fetch_expert_bkt_report(),
        }

    def export_kernel_snapshot( self, filename: str = "kernel_snapshot.md", max_chars: int = 8000 ) -> str:
        """Cleans exports/ of kernel snapshots and exports Kernel telemetry + source files into chunks <= max_chars."""
        import os
        import shutil
        from kernel.config import REPO_ROOT, IGNORE_DIRS

        # Reserve worst-case space for the top banner so total output never exceeds max_chars
        banner_reserve = 110
        body_budget = max(500, max_chars - banner_reserve)

        telemetry_section = (
            "# Level 0 Kernel Snapshot\n"
            "## Live Self-Inspection Telemetry\n"
            f"```json\n{json.dumps(self.inspect_self(), indent=2)}\n```\n"
            "## Active Kernel Source Files"
        )

        sections = [telemetry_section]
        kernel_dir = os.path.join(REPO_ROOT, "src", "kernel")
        file_count = 0

        for root, dirs, files in os.walk(kernel_dir):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".")]
            for fname in sorted(files):
                if fname.endswith(".py"):
                    full_p = os.path.join(root, fname)
                    rel_p = os.path.relpath(full_p, REPO_ROOT).replace("\\", "/")
                    with open(full_p, "r", encoding="utf-8") as f:
                        code = f.read()
                    if code.strip():
                        sections.append(f"### `{rel_p}`\n```python\n{code}\n```")
                        file_count += 1

        # Normalize any oversized single section by splitting cleanly on newlines
        normalized_blocks: list[str] = []
        for sec in sections:
            if len(sec) <= body_budget:
                normalized_blocks.append(sec)
                continue

            lines = sec.splitlines(keepends=True)
            is_code_sec = sec.startswith("### `") and sec.endswith("```")
            header_line = lines[0] if is_code_sec else ""
            current = ""

            for line in lines:
                if len(line) > body_budget:
                    if current:
                        normalized_blocks.append(current.rstrip("\n"))
                        current = ""
                    for i in range(0, len(line), body_budget):
                        normalized_blocks.append(line[i : i + body_budget].rstrip("\n"))
                    continue

                # Account for closing fence if we have to split mid-code-block
                fence_pad = 4 if is_code_sec else 0
                if len(current) + len(line) + fence_pad > body_budget:
                    if is_code_sec and not current.rstrip().endswith("```"):
                        current = current.rstrip("\n") + "\n```"
                    normalized_blocks.append(current.rstrip("\n"))
                    if is_code_sec:
                        cont_header = header_line.rstrip("\n") + " (cont.)\n```python\n"
                        current = cont_header + line
                    else:
                        current = line
                else:
                    current += line

            if current.strip():
                normalized_blocks.append(current.rstrip("\n"))

        # Group normalized blocks into chunks <= body_budget
        chunks: list[str] = []
        current_chunk = ""
        for block in normalized_blocks:
            candidate = f"{current_chunk}\n\n{block}" if current_chunk else block
            if len(candidate) <= body_budget:
                current_chunk = candidate
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = block

        if current_chunk:
            chunks.append(current_chunk)

        out_dir = os.path.join(REPO_ROOT, "exports")
        if os.path.exists(out_dir):
            shutil.rmtree(out_dir)
        os.makedirs(out_dir, exist_ok=True)

        stem, ext = os.path.splitext(filename)
        ext = ext or ".md"
        total_parts = len(chunks)
        written_files = []

        for idx, chunk in enumerate(chunks, start=1):
            if total_parts == 1:
                banner = "> **[Kernel Snapshot — Part 1 of 1 (Complete)]**\n\n"
                part_name = f"{stem}{ext}"
            elif idx < total_parts:
                banner = f"> **[Kernel Snapshot — Part {idx} of {total_parts}]** *(Wait for remaining parts before responding)*\n\n"
                part_name = f"{stem}_part{idx:02d}_of_{total_parts:02d}{ext}"
            else:
                banner = f"> **[Kernel Snapshot — Part {idx} of {total_parts} (Final)]**\n\n"
                part_name = f"{stem}_part{idx:02d}_of_{total_parts:02d}{ext}"

            final_text = f"{banner}{chunk}"
            out_path = os.path.join(out_dir, part_name)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(final_text)
            written_files.append(f"`{part_name}` ({len(final_text)} chars)")

        return (
            f"📦 Cleaned `exports/kernel*` and exported {file_count} kernel files + live telemetry "
            f"across **{total_parts} part(s)** (max {max_chars} chars each):\n- "
            + "\n- ".join(written_files)
        )

    def export_docs_snapshot(self, folders: tuple[str, ...] = ("books", "docs/guides"), max_chars: int = 8000) -> str:
        """
        Exports all Markdown files in `books/` and `docs/guides/` into numbered
        chunk files (`exports/docs_guides_part01.md`, ...) capped at `max_chars`
        each so they can be pasted cleanly into external chat interfaces.
        """
        import glob
        import os
        from datetime import datetime
        from kernel.config import REPO_ROOT

        collected: list[tuple[str, str]] = []
        for folder in folders:
            abs_dir = os.path.join(REPO_ROOT, folder)
            if not os.path.isdir(abs_dir):
                continue
            for root, _, files in os.walk(abs_dir):
                for fn in sorted(files):
                    if not fn.endswith(".md"):
                        continue
                    abs_path = os.path.join(root, fn)
                    rel_path = os.path.relpath(abs_path, REPO_ROOT)
                    with open(abs_path, "r", encoding="utf-8") as f:
                        collected.append((rel_path, f.read().strip()))

        collected.sort(key=lambda x: x[0])
        if not collected:
            return "⚠️ No Markdown files found in `books/` or `docs/guides/`."

        # Build clean blocks per file, sub-splitting large chapters on paragraph boundaries
        blocks: list[str] = []
        for rel_path, content in collected:
            header = f"<!-- === FILE: {rel_path} === -->\n"
            full_block = f"{header}{content}\n"
            if len(full_block) <= max_chars - 200:
                blocks.append(full_block)
            else:
                paragraphs = content.split("\n\n")
                cur = f"{header}"
                part_idx = 1
                for para in paragraphs:
                    # Hard-slice any single giant paragraph/code block that exceeds max_chars
                    sub_chunks = (
                        [para]
                        if len(para) <= max_chars - 300
                        else [para[i : i + max_chars - 300] for i in range(0, len(para), max_chars - 300)]
                    )
                    for sub in sub_chunks:
                        if len(cur) + len(sub) + 2 > max_chars - 200 and cur.strip() != header.strip():
                            blocks.append(cur.rstrip() + "\n")
                            part_idx += 1
                            cur = f"<!-- === FILE: {rel_path} (cont. {part_idx}) === -->\n{sub}\n\n"
                        else:
                            cur += f"{sub}\n\n"
                if cur.strip():
                    blocks.append(cur.rstrip() + "\n")

        # Pack blocks into <= max_chars pages
        pages: list[str] = []
        current_page = ""
        for blk in blocks:
            if len(current_page) + len(blk) + 2 > max_chars - 120 and current_page:
                pages.append(current_page.rstrip())
                current_page = blk
            else:
                current_page = f"{current_page}\n{blk}" if current_page else blk
        if current_page.strip():
            pages.append(current_page.rstrip())

        exports_dir = os.path.join(REPO_ROOT, "exports")
        os.makedirs(exports_dir, exist_ok=True)
        for old_file in glob.glob(os.path.join(exports_dir, "docs_guides_part*.md")):
            os.remove(old_file)

        stamp = datetime.now().isoformat(timespec="seconds")
        written: list[str] = []
        total = len(pages)
        for idx, page_body in enumerate(pages, start=1):
            rel_out = f"exports/docs_guides_part{idx:02d}_of_{total:02d}.md"
            abs_out = os.path.join(REPO_ROOT, rel_out)
            banner = f"<!-- DOCS SNAPSHOT PART {idx}/{total} | Generated: {stamp} -->\n\n"
            with open(abs_out, "w", encoding="utf-8") as f:
                f.write(banner + page_body + "\n")
            written.append(f"`{rel_out}` ({len(banner + page_body)} chars)")

        return (
            f"### 📚 Chunked Books & Guides Export Complete (`<= {max_chars}` chars/file)\n"
            f"- **Source Files ({len(collected)}):** {', '.join(f'`{p}`' for p, _ in collected)}\n"
            f"- **Exported Parts ({total}):**\n  - " + "\n  - ".join(written)
        )

    def _build_memory_context(self, current_query: str) -> str:
        """Builds [CONVERSATION MEMORY] from rolling summary, 12-turn window, and pgvector episodes."""
        blocks = []
        episodes = self.pg.recall_episodes(current_query, limit=2, min_sim=0.62)
        if episodes:
            ep_lines = "\n".join(
                f"- [{e['topic_hint'] or e['episode_id']} (sim={e['similarity']})]: {e['summary_text']}"
                for e in episodes
            )
            blocks.append(f"[PAST CONVERSATION MEMORY — UNVERIFIED EPISODIC CONTEXT]\n{ep_lines}")

        if self.rolling_summary:
            blocks.append(f"[EARLIER IN THIS SESSION — SUMMARY]\n{self.rolling_summary}")

        if self.session_history:
            recent = "\n".join(
                f"User: {t['user']}\nAssistant ({t['expert']}): {t['assistant'][:450]}"
                for t in self.session_history[-12:]
            )
            blocks.append(f"[RECENT CONVERSATION (LAST {len(self.session_history[-12:])} TURNS)]\n{recent}")
        
        return "\n\n".join(blocks)

    def _contextualize_followup(self, query: str) -> str:
        """Expands short deictic follow-ups ('how does that work?') using the prior turn for routing & RAG."""
        if not self.session_history:
            return query
        words = query.split()
        pronouns = {"it", "that", "this", "they", "them", "those", "he", "she"}
        if len(words) <= 10 and any(w.lower().strip("?.!,") in pronouns for w in words):
            last_turn = self.session_history[-1]
            return f"{query} (Context: continuing discussion on '{last_turn['user'][:120]}')"
        return query

    def _record_turn_memory(self, user_msg: str, expert_id: str, assistant_out: str):
        """Appends turn to 12-turn working memory and compresses older turns into rolling + episodic memory."""
        self.session_history.append({
            "user": user_msg,
            "expert": expert_id,
            "assistant": assistant_out,
        })
        if len(self.session_history) > 12:
            evicted = self.session_history[:4]
            self.session_history = self.session_history[4:]
            digest_input = "\n".join(f"U: {x['user']}\nA: {x['assistant'][:350]}" for x in evicted)
            compress_prompt = (
                "Compress these conversation turns into 3 concise bullet points capturing key ideas, "
                "decisions, and open questions:\n\n"
                f"Existing summary: {self.rolling_summary or 'None'}\n\nNew turns:\n{digest_input}"
            )
            new_summary = self.generate(compress_prompt, temperature=0.1, think=False).strip()
            if new_summary:
                self.rolling_summary = new_summary
                self.pg.store_episode(
                    session_id=self.session_id,
                    summary_text=new_summary,
                    topic_hint=evicted[0]["user"][:80],
                )

    def _resolve_clarification(self, reply: str, candidates: list[dict]) -> dict:
        """Resolves a user's clarification reply ('1', '2', expert_id, or description) to a candidate expert."""
        low = reply.strip().lower()
        if low in {"1", "2", "3"}:
            idx = int(low) - 1
            if 0 <= idx < len(candidates):
                return candidates[idx]
        for c in candidates:
            if c["expert_id"] in low or c["display_name"].lower() in low:
                return c
        return candidates[0]

    def execute(self, user_input: str) -> str:
        clean = user_input.strip()
        turn_id = f"turn_{uuid.uuid4().hex[:8]}"

        low = clean.lower()
        bypass_lock = low.startswith("ask ")
        if bypass_lock:
            clean = clean[4:].strip()
            low = clean.lower()

        if not bypass_lock and self.experts["quiz_expert"].active_quiz is not None:
            return self.experts["quiz_expert"].run(clean)["output"]

        # 2. Built-in Self-Reflection & Growth Commands
        low = clean.lower()
        if low in {"inspect", "self", "inspect_self", "status"}:
            self.pending_clarification = None
            return f"### 🪞 Level 0 Kernel Self-Inspection\n```json\n{json.dumps(self.inspect_self(), indent=2)}\n```"

        if low == "sync":
            self.pending_clarification = None
            code_res = self.experts["code_expert"].sync_codebase("src/kernel")
            doc_res = self.doc_loader.sync_markdown_trees()
            return (
                "### 🔄 Level 0 Kernel Sync Complete\n"
                f"```json\n{json.dumps({'code': code_res, 'docs': doc_res}, indent=2)}\n```"
            )

        if low.startswith("doc "):
            method_name = clean[4:].strip()
            doc_res = self.experts["explainer_expert"].document_and_link_method(method_name)
            return f"### 📘 Self-Documentation & Bridge Result\n```json\n{json.dumps(doc_res, indent=2)}\n```"

        if low.startswith("quiz"):
            topic = clean[4:].strip() or "Influence Functions & Kernel Architecture"
            return self.experts["quiz_expert"].run(topic)["output"]

        if low.startswith("research "):
            topic = clean[9:].strip()
            res = self.experts["research_librarian"].run(topic)
            cites = ", ".join(res.get("citations", [])) or "none"
            return f"### 📚 [Research & Reference Librarian]\n\n{res['output']}\n\n---\n🛡️ **Citations**: `{cites}`"

        if low.startswith(("simplify ", "eli5 ")):
            topic = clean.split(maxsplit=1)[1].strip()
            res = self.experts["feynman_simplifier"].run(topic)
            cites = ", ".join(res.get("citations", [])) or "none"
            return f"### 🌱 [Feynman Intuition & ELI5 Simplifier]\n\n{res['output']}\n\n---\n🛡️ **Citations**: `{cites}`"

        if low.startswith("study"):
            topic = clean[5:].strip()
            return self.experts["teacher_expert"].start_study(topic)

        if low in {"export docs", "export books", "export guides"}:
            return self.export_docs_snapshot()

        if low == "export":
            return self.export_kernel_snapshot()

        if low == "progress":
            tree = self.goals.fetch_roadmap_tree()
            card = self.experts["teacher_expert"].get_progress_card()
            concept_bkt = self.goals.format_concept_bkt_report()
            exp_bkt = self.goals.format_expert_training_priorities()
            return f"{card}\n\n{concept_bkt}\n\n{tree}\n\n{exp_bkt}"

        if low.startswith("train "):
            target_eid = clean[6:].strip()
            res = self.trainer.train_expert_lora(expert_id=target_eid)
            return f"### 🏋️ Level 1 LoRA Compilation Result (`{target_eid}`)\n```json\n{json.dumps(res, indent=2)}\n```"

        if low.startswith("plan "):
            parts = [p.strip() for p in clean[5:].split("|")]
            if len(parts) < 4:
                return "⚠️ Format: `plan <pillar_id> | <goal_id> | <title> | <step1, step2, ...>`"
            pillar_id, goal_id, title, steps_raw = parts[:4]
            steps = [s.strip() for s in steps_raw.split(",") if s.strip()]
            res = self.goals.register_plan(goal_id, pillar_id, title, steps)
            return f"✅ Registered plan `{goal_id}` under `{pillar_id}`: `{json.dumps(res)}`"

        if low.startswith("route_feedback "):
            _, correct_eid = clean.split(maxsplit=1)
            correct_eid = correct_eid.strip()
            if not self.last_turn:
                return "⚠️ No prior turn in this session to give routing feedback on."
            prev_q = self.last_turn["query"]
            prev_tid = self.last_turn["turn_id"]
            sid = self.experts["growth_expert"].add_training_sample(
                expert_id="orchestrator",
                prompt_text=prev_q,
                target_text=correct_eid,
                source_uri="human_route_feedback",
            )
            cent_res = self.experts["growth_expert"].update_routing_centroid(correct_eid, prev_q)
            self.goals.update_expert_skill_bkt("orchestrator", "intent_routing", demonstrated=False)
            attr_res = self.experts["growth_expert"].compute_attribution(
                turn_id=prev_tid,
                expert_id="orchestrator",
                test_prompt=prev_q,
                test_output=correct_eid,
                reward_signal=1.0,
            )
            return (
                f"### 🧭 Routing Gate Updated (`{self.last_turn['routed_expert']}` → `{correct_eid}`)\n"
                f"- **Logged Sample:** `{sid}` under `orchestrator`\n"
                f"- **Centroid Update:** `{cent_res['status']}`\n"
                f"- **Top Influential Routing Samples:** `{attr_res.get('attributions', [])[:3]}`"
            )

        if low.startswith("sample "):
            parts = [p.strip() for p in clean[7:].split("|")]
            if len(parts) < 3:
                return "⚠️ Format: `sample <expert_id> | <prompt> | <target>`"
            eid, p_txt, t_txt = parts[:3]
            sid = self.experts["growth_expert"].add_training_sample(
                expert_id=eid, prompt_text=p_txt, target_text=t_txt, source_uri="interactive_curation"
            )
            return f"✅ Added training sample `{sid}` to `{eid}` (PostgreSQL 18 + FalkorDB)."

        if low.startswith("spawn "):
            parts = [p.strip() for p in clean[6:].split("|")]
            if len(parts) < 3:
                return "⚠️ Format: `spawn <expert_id> | <display_name> | <description> [| <system_prompt>]`"
            eid, d_name, desc = parts[:3]
            sys_prompt = (
                parts[3]
                if len(parts) >= 4 and parts[3]
                else f"You are {d_name}, a specialized Level 1 micro-expert. {desc} Ground every answer strictly in verified context and deterministic constraints."
            )
            return self.experts["growth_expert"].spawn_level1_expert(
                expert_id=eid, display_name=d_name, description=desc, system_prompt=sys_prompt
            )

        # 3. Dynamic pgvector Routing Gate + Clarification Margin Check
        routed_query = self._contextualize_followup(clean)
        mem_ctx = self._build_memory_context(routed_query)
        for exp in self.experts.values():
            exp.memory_context = mem_ctx
        
        if self.pending_clarification:
            original_q = self.pending_clarification["query"]
            candidates = self.pending_clarification["candidates"]
            self.pending_clarification = None
            chosen = self._resolve_clarification(clean, candidates)
            self.experts["growth_expert"].add_training_sample(
                expert_id="orchestrator",
                prompt_text=original_q,
                target_text=chosen["expert_id"],
                source_uri="clarification_feedback",
            )
            clean = original_q
        else:
            ranked = self.gate_select_expert(routed_query)
            top1, top2 = ranked[0], ranked[1]
            if (top1["gate_score"] - top2["gate_score"]) < 0.52:
                self.pending_clarification = {"query": clean, "candidates": ranked[:4]}
                options = "\n".join(
                    f"{i}. **{c['display_name']}** (`{c['expert_id']}`) — {c['description']}"
                    for i, c in enumerate(ranked[:4], start=1)
                )
                return (
                    f"### 🤔 Quick Clarification Before I Dive In\n"
                    f"Your request could go a few helpful directions. Which approach fits best right now?\n\n"
                    f"{options}\n\n"
                    f"*Reply with `1`, `2`, `3`, or `4`, or clarify your goal—I'll remember your preference for similar questions.*"
                )
            chosen = top1

        eid = chosen["expert_id"]
        self.last_turn = {"turn_id": turn_id, "query": clean, "routed_expert": eid}

        if eid in self.experts:
            res = self.experts[eid].run(clean)
        else:
            # Level 1+ Dynamic Micro-Expert with Few-Shot Exemplar Retrieval
            dyn = BaseMicroExpert(eid, self.pg, self.gs, self.verifier)
            prof = dyn.get_profile()
            exs = dyn.fetch_relevant_exemplars(clean, limit=3)
            ex_ctx = "\n".join([f"Q: {e['prompt_text']}\nA: {e['target_text']}" for e in exs])
            out = dyn.generate(f"{prof['system_prompt']}\n\n[EXEMPLARS]\n{ex_ctx}\n\n[QUERY]\n{clean}")
            res = {"output": out, "citations": [e["sample_id"] for e in exs]}

        # Background BKT passive-exposure telemetry (Human)
        if eid in {"explainer_expert", "code_expert", "feynman_simplifier"} and res.get("citations"):
            for cite in res["citations"][:2]:
                doc_or_file = cite.split("::")[0]
                self.goals.observe_concept_evidence(
                    topic_or_path=doc_or_file,
                    demonstrated=True,
                    p_transit=0.08,
                )

        # Symmetric Expert BKT telemetry (Machine)
        has_citations = len(res.get("citations", [])) > 0
        ver_passed = bool(res.get("verification", {}).get("passed", True)) and has_citations
        self.goals.update_expert_skill_bkt(eid, "grounded_execution", demonstrated=ver_passed)
        self.goals.update_expert_skill_bkt("orchestrator", "intent_routing", demonstrated=True, p_transit=0.10)

        cites = ", ".join(res.get("citations", [])) or "none"
        self._record_turn_memory(clean, eid, res["output"])
        return (
            f"### 🧠 [{chosen['display_name']}] *(Level {chosen['level']} | `{chosen['model_name']}` | Gate: `{chosen['gate_score']}`)*\n\n"
            f"{res['output']}\n\n---\n🛡️ **Citations**: `{cites}`"
        )

if __name__ == "__main__":
    orch = KernelOrchestrator()
    quiz_expert = orch.experts["quiz_expert"]
    print("🚀 Level 0 Kernel Orchestrator Live!")
    print("Commands: 'inspect' | 'sync' | 'quiz <topic>' | 'study <topic>' | 'progress' | or ask anything.\n")
    while True:
        try:
            if  quiz_expert.active_quiz is not None:
                prompt_label = "QUIZ > "
            else:
                prompt_label = "KERNEL > "

            q = input(prompt_label).strip()
            if not q:
                continue
            if q.lower() in {"exit", "quit"}:
                break
            print(f"\n{orch.execute(q)}\n")
        except (KeyboardInterrupt, EOFError):
            break
