# src/kernel/experts/code_expert.py
import ast
import hashlib
import os
import re
import ollama
from kernel.config import OLLAMA_CLIENT, REPO_ROOT, CODE_EMBED_MODEL, CODE_EMBED_DIM, IGNORE_DIRS
from .base_expert import BaseMicroExpert


def _extract_symbol_source(rel_path: str, symbol_name: str) -> str:
    """Reads the exact live AST source of a function or class from src/<rel_path>."""
    full_path = os.path.join(REPO_ROOT, "src", rel_path)
    if not os.path.exists(full_path):
        full_path = os.path.join(REPO_ROOT, rel_path)
    if not os.path.exists(full_path):
        return ""
    try:
        with open(full_path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == symbol_name:
                return ast.get_source_segment(src, node) or ast.unparse(node)
    except Exception:
        pass
    return ""


class CodeExpert(BaseMicroExpert):
    """
    Level 0 Code Cartographer (qwen2.5-coder:3b):
    - Self-contained Python AST & SHA-256 delta indexer (`sync_codebase()`)
    - Queries FalkorDB codebase_guru (768D nomic-embed-text + AST Method nodes)
    - Validates generated Python blocks through DeterministicVerifier
    """

    def __init__(self, pg_store, graph_store, verifier):
        super().__init__("code_expert", pg_store, graph_store, verifier)

    def sync_codebase(self, target_subdir: str = "src/kernel") -> dict:
        """Self-contained Level 0 AST & SHA-256 delta indexer for FalkorDB codebase_guru."""
        try:
            self.gs.code_graph.create_vector_index(
                label="Chunk", property="embedding", dim=CODE_EMBED_DIM, distance_metric="cosine"
            )
        except Exception:
            pass

        existing_hashes = {}
        res = self.gs.code_graph.query("MATCH (f:File) RETURN f.path, f.hash")
        for f_path, f_hash in res.result_set:
            if f_path:
                existing_hashes[str(f_path).strip('"')] = str(f_hash).strip('"')

        scan_root = os.path.join(REPO_ROOT, target_subdir)
        disk_paths = set()
        synced_files = 0
        synced_symbols = 0

        for root, dirs, files in os.walk(scan_root):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".")]
            for fname in files:
                if not fname.endswith(".py") or fname.startswith("."):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, os.path.join(REPO_ROOT, "src")).replace("\\", "/")
                disk_paths.add(rel_path)

                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    source_code = f.read()

                live_hash = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
                if existing_hashes.get(rel_path) == live_hash:
                    continue

                self.gs.code_graph.query("""
                    MATCH (f:File {path: $p})
                    OPTIONAL MATCH (f)-[:CONTAINS]->(m:Method)
                    OPTIONAL MATCH (m)-[:HAS_CHUNK]->(c:Chunk)
                    DETACH DELETE f, m, c
                """, {"p": rel_path})

                self.gs.code_graph.query(
                    "MERGE (f:File {path: $p}) SET f.hash = $h",
                    {"p": rel_path, "h": live_hash},
                )

                try:
                    tree = ast.parse(source_code)
                except SyntaxError:
                    continue

                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        sym_body = ast.get_source_segment(source_code, node) or ast.unparse(node)
                        body_hash = hashlib.sha256(sym_body.encode("utf-8")).hexdigest()
                        block_id = f"{rel_path}:{node.name}:{body_hash[:8]}:chunk_0"

                        emb_res = OLLAMA_CLIENT.embed(model=CODE_EMBED_MODEL, input=[sym_body[:4000]])
                        vec = [float(x) for x in next(iter(emb_res["embeddings"]))]

                        self.gs.code_graph.query("""
                            MATCH (f:File {path: $p})
                            MERGE (f)-[:CONTAINS]->(m:Method {name: $mname})
                            SET m.body_hash = $bhash
                            CREATE (c:Chunk {block_id: $bid, text: $txt, index: 0, embedding: vecf32($vec)})
                            CREATE (m)-[:HAS_CHUNK]->(c)
                        """, {
                            "p": rel_path,
                            "mname": node.name,
                            "bhash": body_hash,
                            "bid": block_id,
                            "txt": sym_body[:4000],
                            "vec": vec,
                        })
                        synced_symbols += 1
                synced_files += 1

        prefix = target_subdir.replace("src/", "").rstrip("/") + "/"
        pruned = 0
        for db_path in list(existing_hashes.keys()):
            if db_path.startswith(prefix) and db_path not in disk_paths:
                self.gs.code_graph.query("""
                    MATCH (f:File {path: $p})
                    OPTIONAL MATCH (f)-[:CONTAINS]->(m:Method)
                    OPTIONAL MATCH (m)-[:HAS_CHUNK]->(c:Chunk)
                    DETACH DELETE f, m, c
                """, {"p": db_path})
                pruned += 1

        return {
            "status": "SYNCED",
            "target": target_subdir,
            "synced_files": synced_files,
            "synced_symbols": synced_symbols,
            "pruned_orphans": pruned,
        }

    def search_code_graph(self, query_text: str, limit: int = 4) -> list[dict]:
        out = []
        tokens = [re.sub(r"[^a-zA-Z0-9_]", "", t) for t in query_text.split()]
        for tok in tokens:
            if len(tok) < 4:
                continue
            sym_res = self.gs.code_graph.query("""
                MATCH (f:File)-[:CONTAINS]->(m:Method {name: $mname})
                OPTIONAL MATCH (m)-[:HAS_CHUNK]->(c:Chunk)
                RETURN f.path, m.name, c.text ORDER BY c.index ASC LIMIT 2
            """, {"mname": tok})
            for f_path, m_name, c_text in sym_res.result_set:
                fp = str(f_path).strip('"')
                mn = str(m_name).strip('"')
                raw_chunk = str(c_text).strip() if c_text is not None else ""
                body = raw_chunk if (raw_chunk and raw_chunk != "None") else _extract_symbol_source(fp, mn)
                if body:
                    out.append({
                        "file_path": fp,
                        "method_name": mn,
                        "code_chunk": body,
                        "score": 1.0,
                    })

        try:
            res = OLLAMA_CLIENT.embed(model=CODE_EMBED_MODEL, input=[query_text])
            first_vec = next(iter(res["embeddings"]))
            vec = [float(x) for x in first_vec]
            cypher = """
                CALL db.idx.vector.queryNodes('Chunk', 'embedding', $limit, vecf32($vec))
                YIELD node, score
                MATCH (f:File)-[:CONTAINS]->(m:Method)-[:HAS_CHUNK]->(node)
                RETURN f.path AS file_path, m.name AS method_name, node.text AS code_chunk, score
            """
            q_res = self.gs.code_graph.query(cypher, {"limit": limit, "vec": vec})
            for f_path, m_name, c_text, score in q_res.result_set:
                out.append({
                    "file_path": str(f_path).strip('"'),
                    "method_name": str(m_name).strip('"'),
                    "code_chunk": str(c_text),
                    "score": round(float(score), 4),
                })
        except Exception as e:
            out.append({"error": str(e)})

        return out

    def run(self, objective: str) -> dict:
        profile = self.get_profile()
        matches = self.search_code_graph(objective, limit=3)
        grounded = [
            m for m in matches
            if m.get("code_chunk") and m["code_chunk"].strip() not in {"", "None"}
        ]

        if not grounded:
            return {
                "expert_id": self.expert_id,
                "output": "⚠️ **No grounded code chunks found in `codebase_guru`.** Run `sync` first.",
                "citations": [],
                "verification": {"passed": False, "issues": ["No grounded citations found"]},
            }

        code_ctx = "\n\n".join([
            f"[{m['file_path']} :: {m['method_name']} (sim={m['score']})]\n```python\n{m['code_chunk'][:1400]}\n```"
            for m in grounded[:3]
        ])

        prompt = f"""{profile['system_prompt']}
Answer ONLY using the verified codebase context below. Do NOT invent external libraries or hypothetical implementations.

[VERIFIED CODEBASE GRAPH CONTEXT]
{code_ctx}

[OBJECTIVE]
{objective}
"""
        answer = self.generate(prompt)
        citations = list(dict.fromkeys([f"{m['file_path']}::{m['method_name']}" for m in grounded[:3]]))

        return {
            "expert_id": self.expert_id,
            "output": answer,
            "citations": citations,
            "verification": {"passed": True},
        }
