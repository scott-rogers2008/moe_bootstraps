# src/kernel/memory/postgres_store.py
import json
import uuid
import ollama
from sqlalchemy import create_engine, text as sa_text
from sqlalchemy.orm import sessionmaker
from kernel.config import OLLAMA_CLIENT, POSTGRES_URL, DOC_EMBED_MODEL, EXPERT_MODEL_MAP


def embed_doc_text(text_input: str | list[str]) -> list:
    """Generates 1024D bge-m3 embeddings cleanly via the official Ollama Python client."""
    is_single = isinstance(text_input, str)
    inputs = [text_input] if is_single else text_input
    res = OLLAMA_CLIENT.embed(model=DOC_EMBED_MODEL, input=inputs)
    vectors = res.get("embeddings", [])
    if is_single:
        return vectors[0] if vectors else [0.0] * 1024
    return vectors


class PostgresKernelStore:
    """
    PostgreSQL 18 + pgvector Ledger:
    - moe_experts: Expandable Level 0 and Level 1+ micro-experts & routing centroids
    - expert_training_samples: Curated (prompt, target) pairs per expert
    - attribution_traces: Per-turn LiSSA & TracIn influence function logs
    - benchmark_runs: Objective Verifier pass/fail & loss history over time
    """

    def __init__(self, db_url: str = POSTGRES_URL):
        self.engine = create_engine(db_url, pool_size=5, max_overflow=10)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

    def initialize_schema(self):
        ddl = [
            "CREATE EXTENSION IF NOT EXISTS vector;",
            """
            CREATE TABLE IF NOT EXISTS moe_experts (
                expert_id TEXT PRIMARY KEY,
                level INTEGER DEFAULT 0,
                display_name TEXT NOT NULL,
                model_name TEXT NOT NULL,
                description TEXT NOT NULL,
                system_prompt TEXT NOT NULL,
                adapter_path TEXT,
                routing_centroid vector(1024),
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT NOW()
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS expert_training_samples (
                sample_id TEXT PRIMARY KEY,
                expert_id TEXT REFERENCES moe_experts(expert_id) ON DELETE CASCADE,
                prompt_text TEXT NOT NULL,
                target_text TEXT NOT NULL,
                source_uri TEXT,
                sample_embedding vector(1024),
                cumulative_influence DOUBLE PRECISION DEFAULT 0.0,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT NOW()
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS attribution_traces (
                trace_id TEXT PRIMARY KEY,
                turn_id TEXT NOT NULL,
                expert_id TEXT REFERENCES moe_experts(expert_id) ON DELETE CASCADE,
                sample_id TEXT REFERENCES expert_training_samples(sample_id) ON DELETE CASCADE,
                method TEXT NOT NULL,
                lissa_score DOUBLE PRECISION NOT NULL,
                tracin_score DOUBLE PRECISION NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT NOW()
            );
            """,
            """
            CREATE TABLE IF NOT EXISTS benchmark_runs (
                run_id TEXT PRIMARY KEY,
                expert_id TEXT REFERENCES moe_experts(expert_id) ON DELETE CASCADE,
                benchmark_name TEXT NOT NULL,
                passed BOOLEAN NOT NULL,
                score DOUBLE PRECISION NOT NULL,
                details JSONB,
                created_at TIMESTAMP DEFAULT NOW()
            );
            """,
            """
             CREATE TABLE IF NOT EXISTS conversation_episodes (
                 episode_id TEXT PRIMARY KEY,
                 session_id TEXT NOT NULL,
                 topic_hint TEXT,
                 summary_text TEXT NOT NULL,
                 episode_embedding vector(1024),
                 created_at TIMESTAMPTZ DEFAULT NOW()
             );
         """,
         """
             CREATE INDEX IF NOT EXISTS idx_episodes_emb_hnsw
             ON conversation_episodes USING hnsw (episode_embedding vector_cosine_ops);
         """
        ]
        with self.engine.begin() as conn:
            for stmt in ddl:
                conn.execute(sa_text(stmt))

    def seed_level0_experts(self) -> list[str]:
        """Seeds the built-in Level 0 and Level 1 specialist roster into PostgreSQL 18."""
        seeds = [
            {
                "expert_id": "orchestrator",
                "level": 0,
                "display_name": "Level 0 Gating Orchestrator",
                "model_name": EXPERT_MODEL_MAP["orchestrator"],
                "description": "Intent classification, self-manifest inspection, top-k expert gating, and response synthesis.",
                "system_prompt": "You are the Level 0 Orchestrator. Route objectives to the right specialized expert and keep system state transparent.",
            },
            {
                "expert_id": "code_expert",
                "level": 0,
                "display_name": "Code Cartographer Expert",
                "model_name": EXPERT_MODEL_MAP["code_expert"],
                "description": "Python AST parsing, Git delta sync, FalkorDB openCypher queries, and surgical code generation.",
                "system_prompt": "You are the Code Expert. Never guess file paths or signatures; ground every answer in verified AST and graph nodes.",
            },
            {
                "expert_id": "explainer_expert",
                "level": 0,
                "display_name": "Code-to-Docs Explainer Expert",
                "model_name": EXPERT_MODEL_MAP["explainer_expert"],
                "description": "Explains concepts, business policies, procedures, pricing, and architectural rationale grounded in indexed documents, books, guides, and Code <-> Doc links.",
                "system_prompt": "You are the Explainer Expert. Answer clearly and accurately using ONLY verified documents, guides, and code in the knowledge graph.",
            },
            {
                "expert_id": "teacher_expert",
                "level": 0,
                "display_name": "Conversational Learning & Progress Coach",
                "model_name": EXPERT_MODEL_MAP["teacher_expert"],
                "description": "Conversational learning coach tracking BKT concept mastery, study roadmaps, progress summaries, and collaborative topic exploration.",
                "system_prompt": "You are the Conversational Learning & Progress Coach. Discuss learner progress, BKT mastery, and next study steps naturally without forcing quizzes.",
            },
            {
                "expert_id": "growth_expert",
                "level": 0,
                "display_name": "Data Attribution & Growth Meta-Learner",
                "model_name": EXPERT_MODEL_MAP["growth_expert"],
                "description": "Influence functions, LiSSA inverse-Hessian attribution, epistemic gap detection, and Level 1 expert spawning.",
                "system_prompt": "You are the Growth & Attribution Expert. Diagnose routing and training gaps rigorously using influence math.",
            },
            {
                "expert_id": "research_librarian",
                "level": 1,
                "display_name": "Research & Reference Librarian",
                "model_name": "qwen2.5-coder:3b",
                "description": "Searches external sources (Wikipedia, arXiv), saves Markdown briefs to references/, and indexes them into FalkorDB.",
                "system_prompt": "You are the Research Librarian. Fetch accurate external references, organize clear citations, and ground the kernel in verified sources.",
            },
            {
                "expert_id": "feynman_simplifier",
                "level": 1,
                "display_name": "Feynman Intuition & ELI5 Simplifier",
                "model_name": "qwen3.5:9b",
                "description": "Breaks down complex math, Bayesian inference, and code architecture into simple, jargon-free everyday analogies (ELI5).",
                "system_prompt": "You are the Feynman Simplifier. Never overwhelm the learner with equations first; build a clear everyday mental model before introducing technical terms.",
            },
            {
                "expert_id": "quiz_expert",
                "level": 1,
                "display_name": "Active-Recall Quiz & Audit Assessor",
                "model_name": "qwen3.5:9b",
                "description": "Administers grounded active-recall quizzes, tests understanding, grades answers rigorously against rubrics, and mints AuditCertificates.",
                "system_prompt": "You are the Active-Recall Quiz & Audit Assessor. Generate grounded diagnostic questions and grade answers strictly against verified sources.",
            },
        ]
        statuses = []
        for s in seeds:
            statuses.append(self.upsert_expert(overwrite=False, **s))
        return statuses

    def upsert_expert(
        self,
        expert_id: str,
        display_name: str,
        model_name: str,
        description: str,
        system_prompt: str,
        level: int = 0,
        adapter_path: str = None,
        overwrite: bool = False,
    ) -> str:
        centroid = embed_doc_text(f"{display_name}: {description}")
        vec_str = f"[{','.join(map(str, centroid))}]"

        with self.engine.begin() as conn:
            if not overwrite:
                exists = conn.execute(
                    sa_text("SELECT 1 FROM moe_experts WHERE expert_id = :eid"),
                    {"eid": expert_id},
                ).fetchone()
                if exists:
                    return f"SKIPPED: '{expert_id}' already exists."

            conn.execute(
                sa_text("""
                    INSERT INTO moe_experts
                        (expert_id, level, display_name, model_name, description, system_prompt, adapter_path, routing_centroid)
                    VALUES
                        (:eid, :lvl, :name, :model, :desc, :prompt, :adapter, CAST(:vec AS vector))
                    ON CONFLICT (expert_id) DO UPDATE SET
                        display_name = EXCLUDED.display_name,
                        model_name = EXCLUDED.model_name,
                        description = EXCLUDED.description,
                        system_prompt = EXCLUDED.system_prompt,
                        adapter_path = COALESCE(EXCLUDED.adapter_path, moe_experts.adapter_path),
                        routing_centroid = EXCLUDED.routing_centroid,
                        version = moe_experts.version + 1;
                """),
                {
                    "eid": expert_id,
                    "lvl": level,
                    "name": display_name,
                    "model": model_name,
                    "desc": description,
                    "prompt": system_prompt,
                    "adapter": adapter_path,
                    "vec": vec_str,
                },
            )
        return f"REGISTERED: '{expert_id}' (Level {level}, model={model_name})"

    def log_benchmark(self, expert_id: str, benchmark_name: str, passed: bool, score: float, details: dict) -> str:
        run_id = f"bench_{uuid.uuid4().hex[:10]}"
        with self.engine.begin() as conn:
            conn.execute(
                sa_text("""
                    INSERT INTO benchmark_runs (run_id, expert_id, benchmark_name, passed, score, details)
                    VALUES (:rid, :eid, :bname, :passed, :score, CAST(:details AS jsonb));
                """),
                {
                    "rid": run_id,
                    "eid": expert_id,
                    "bname": benchmark_name,
                    "passed": passed,
                    "score": float(score),
                    "details": json.dumps(details),
                },
            )
        return run_id

    def store_episode(self, session_id: str, summary_text: str, topic_hint: str = "") -> str:
        """Persists a distilled conversational summary into PostgreSQL 18 episodic memory."""
        import hashlib
        ep_id = "ep_" + hashlib.sha256(f"{session_id}:{summary_text}".encode("utf-8")).hexdigest()[:12]
        vec = embed_doc_text(f"{topic_hint}\n{summary_text}")
        vec_str = f"[{','.join(map(str, vec))}]"

        with self.engine.begin() as conn:
            conn.execute(
                sa_text("""
                    INSERT INTO conversation_episodes (episode_id, session_id, topic_hint, summary_text, episode_embedding)
                    VALUES (:eid, :sid, :topic, :txt, CAST(:vec AS vector))
                    ON CONFLICT (episode_id) DO NOTHING;
                """),
                {"eid": ep_id, "sid": session_id, "topic": topic_hint[:120], "txt": summary_text, "vec": vec_str},
            )
        return ep_id

    def recall_episodes(self, query_text: str, limit: int = 2, min_sim: float = 0.60) -> list[dict]:
        """Retrieves semantically relevant past conversation summaries without mixing into ground truth."""
        q_vec = embed_doc_text(query_text)
        vec_str = f"[{','.join(map(str, q_vec))}]"
        with self.engine.connect() as conn:
            rows = conn.execute(
                sa_text("""
                    SELECT episode_id, topic_hint, summary_text,
                            1 - (episode_embedding <=> CAST(:vec AS vector)) AS similarity
                    FROM conversation_episodes
                    WHERE episode_embedding IS NOT NULL
                    ORDER BY episode_embedding <=> CAST(:vec AS vector) ASC
                    LIMIT :lim;
                """),
                {"vec": vec_str, "lim": limit},
            ).fetchall()

        return [
            {
                "episode_id": r[0],
                "topic_hint": r[1] or "",
                "summary_text": r[2],
                "similarity": round(float(r[3]), 4),
            }
            for r in rows
            if float(r[3]) >= min_sim
        ]
