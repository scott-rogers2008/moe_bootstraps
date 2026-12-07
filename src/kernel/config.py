# src/kernel/config.py
import os
import subprocess
from dataclasses import dataclass

def get_git_root(start_path: str = ".") -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start_path,
            stderr=subprocess.DEVNULL,
        )
        return os.path.abspath(out.decode("utf-8").strip())
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return os.path.abspath(start_path)

REPO_ROOT = os.getenv("MOE_REPO_ROOT", get_git_root())

# PostgreSQL 18 + pgvector (defaults to native localhost; overridden by docker-compose.yml)
PSQL_HOST = os.getenv("PSQL_HOST", "localhost")
PSQL_PORT = int(os.getenv("PSQL_PORT", "5432"))
PSQL_USER = os.getenv("PSQL_USER", os.getenv("USER", "postgres"))
PSQL_PASSWORD = os.getenv("PSQL_PASSWORD", "")
PSQL_DB = os.getenv("PSQL_DB", "moe_memory")

def get_postgres_url() -> str:
    auth = f"{PSQL_USER}:{PSQL_PASSWORD}@" if PSQL_PASSWORD else f"{PSQL_USER}@"
    return f"postgresql+psycopg://{auth}{PSQL_HOST}:{PSQL_PORT}/{PSQL_DB}"

PSQL_URL = get_postgres_url()
POSTGRES_URL = PSQL_URL

# FalkorDB (defaults to native localhost:6379; overridden by docker-compose.yml)
FALKOR_HOST = os.getenv("FALKOR_HOST", "localhost")
FALKOR_PORT = int(os.getenv("FALKOR_PORT", "6379"))

# Ollama (official `ollama` Python SDK automatically reads OLLAMA_HOST if set)
import ollama
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_CLIENT = ollama.Client(host=OLLAMA_HOST)

# Tiered Local Models
EXPERT_MODEL_MAP = {
    "orchestrator": os.getenv("MOE_SMALL_MODEL", "qwen2.5-coder:3b"),
    "code_expert": os.getenv("MOE_SMALL_MODEL", "qwen2.5-coder:3b"),
    "explainer_expert": os.getenv("MOE_LARGE_MODEL", "qwen3.5:9b"),
    "teacher_expert": os.getenv("MOE_LARGE_MODEL", "qwen3.5:9b"),
    "growth_expert": os.getenv("MOE_SMALL_MODEL", "qwen2.5-coder:3b"),
}

CODE_EMBED_MODEL = os.getenv("CODE_EMBED_MODEL", "nomic-embed-text:latest")
CODE_EMBED_DIM = 768

DOC_EMBED_MODEL = os.getenv("DOC_EMBED_MODEL", "bge-m3:latest")
DOC_EMBED_DIM = 1024

IGNORE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "refactor_prompts",
    "archive",
    "models",
    "adapters",
}


@dataclass(frozen=True)
class KernelManifest:
    version: str = "0.1.0-level0"
    repo_root: str = REPO_ROOT
    postgres_host: str = PSQL_HOST
    postgres_db: str = PSQL_DB
    falkor_host: str = FALKOR_HOST
    falkor_port: int = FALKOR_PORT
    ollama_host: str = OLLAMA_HOST
    expert_models: dict = None

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "repo_root": self.repo_root,
            "postgres": f"{self.postgres_host}:{PSQL_PORT}/{self.postgres_db}",
            "falkordb": f"{self.falkor_host}:{self.falkor_port}",
            "ollama_host": self.ollama_host,
            "expert_models": self.expert_models or EXPERT_MODEL_MAP,
            "embeddings": {
                "code": {"model": CODE_EMBED_MODEL, "dim": CODE_EMBED_DIM},
                "docs_and_attribution": {"model": DOC_EMBED_MODEL, "dim": DOC_EMBED_DIM},
            },
        }
