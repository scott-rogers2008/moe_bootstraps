# src/kernel/memory/doc_loader.py
import os
import re
import hashlib
from datetime import date
import numpy as np
from kernel.config import REPO_ROOT, DOC_EMBED_DIM, IGNORE_DIRS
from kernel.memory.postgres_store import embed_doc_text


class KernelDocLoader:
    """
    Level 0 Document & Project Manifest Loader:
    Ingests authored Markdown files (docs/, books/, references/, goals/) AND
    root project manifests (README.md, pyproject.toml, .gitignore) into FalkorDB
    `document_rag_graph` using bge-m3 semantic chunking, then bridges them to
    Python AST methods via `graph_store.link_code_and_docs()`.
    """

    DEFAULT_FOLDERS = ["docs", "books", "references", "goals"]
    DEFAULT_ROOT_FILES = ["README.md", "pyproject.toml", ".gitignore"]

    def __init__(self, graph_store, min_chars: int = 400, max_chars: int = 2000):
        self.gs = graph_store
        self.min_chars = min_chars
        self.max_chars = max_chars

    def _clean_text(self, text: str) -> str:
        """Strips image embeds and table dividers before computing semantic similarity."""
        text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
        text = re.sub(r"\|[\s\-:|]+\|", "", text)
        return " ".join(text.split())

    def semantic_chunk(self, text: str, sensitivity: float = 0.9) -> list[str]:
        """Splits text along semantic similarity drops using 1024D bge-m3 embeddings."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if not paragraphs:
            return []
        if len(paragraphs) == 1:
            return [paragraphs.pop(0)]

        cleaned = [self._clean_text(p) or p for p in paragraphs]
        raw_vecs = embed_doc_text(cleaned)
        vecs = [np.array(v, dtype=np.float64) for v in raw_vecs]

        sims = []
        for idx in range(len(vecs) - 1):
            v_curr, v_next = vecs[idx], vecs[idx + 1]
            n1, n2 = np.linalg.norm(v_curr), np.linalg.norm(v_next)
            sims.append(float(np.dot(v_curr, v_next) / (n1 * n2)) if (n1 > 0 and n2 > 0) else 0.0)

        valid_sims = [s for s in sims if s > 0.0]
        threshold = float(np.mean(valid_sims) - sensitivity * np.std(valid_sims)) if valid_sims else 0.5

        chunks = []
        para_iter = iter(paragraphs)
        current = [next(para_iter)]

        for sim_score, next_para in zip(sims, para_iter):
            cur_len = len("\n\n".join(current))
            if cur_len >= self.max_chars or (cur_len >= self.min_chars and sim_score < threshold):
                chunks.append("\n\n".join(current))
                current = [next_para]
            else:
                current.append(next_para)

        if current:
            chunks.append("\n\n".join(current))
        return chunks

    def _collect_target_files(self, folders: list[str], root_files: list[str]) -> list[tuple[str, str]]:
        """Returns sorted list of (rel_path, abs_path) tuples across managed folders and root manifests."""
        collected = []

        for fname in root_files:
            abs_p = os.path.join(REPO_ROOT, fname)
            if os.path.isfile(abs_p):
                collected.append((fname, abs_p))

        for folder in folders:
            scan_dir = os.path.join(REPO_ROOT, folder)
            if not os.path.isdir(scan_dir):
                continue
            for root, dirs, files in os.walk(scan_dir):
                dirs[:] = sorted([d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".")])
                for fname in sorted(files):
                    if not fname.endswith(".md") or ".aider" in fname:
                        continue
                    abs_p = os.path.join(root, fname)
                    rel_p = os.path.relpath(abs_p, REPO_ROOT).replace("\\", "/")
                    collected.append((rel_p, abs_p))

        return collected

    def sync_markdown_trees(
        self,
        target_folders: list[str] = None,
        root_files: list[str] = None,
    ) -> dict:
        """
        Syncs SHA-256 deltas for managed Markdown folders and root project manifests
        into `document_rag_graph`, prunes deleted documents, and triggers Code <-> Doc linking.
        """
        try:
            self.gs.doc_graph.query(
                f"CREATE VECTOR INDEX FOR (c:Chunk) ON (c.embedding) "
                f"OPTIONS {{dimension: {DOC_EMBED_DIM}, similarityFunction: 'cosine'}}"
            )
        except Exception:
            pass

        folders = target_folders if target_folders is not None else list(self.DEFAULT_FOLDERS)
        manifests = root_files if root_files is not None else list(self.DEFAULT_ROOT_FILES)

        db_hashes = {}
        res = self.gs.doc_graph.query("MATCH (d:Document) RETURN d.path, d.hash")
        for d_path, d_hash in res.result_set:
            if d_path:
                db_hashes[str(d_path).strip('"')] = str(d_hash).strip('"')

        target_entries = self._collect_target_files(folders, manifests)
        discovered_paths = {rel_p for rel_p, _ in target_entries}

        indexed_docs = 0
        created_chunks = 0

        for rel_path, abs_path in target_entries:
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            live_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if db_hashes.get(rel_path) == live_hash:
                continue

            self.gs.doc_graph.query("""
                MATCH (d:Document {path: $p})
                OPTIONAL MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d)
                DETACH DELETE d, c
            """, {"p": rel_path})

            doc_source = "root_project_manifest" if rel_path in manifests else "authored_workspace_doc"
            self.gs.doc_graph.query("""
                MERGE (d:Document {path: $p})
                SET d.title = $title, d.hash = $hash, d.last_update = $today, d.source = $src
            """, {
                "p": rel_path,
                "title": os.path.basename(rel_path),
                "hash": live_hash,
                "today": date.today().isoformat(),
                "src": doc_source,
            })

            chunks = self.semantic_chunk(content)
            if chunks:
                chunk_vecs = embed_doc_text(chunks)
                for seq, (c_text, vec) in enumerate(zip(chunks, chunk_vecs)):
                    self.gs.doc_graph.query("""
                        MATCH (d:Document {path: $p})
                        CREATE (c:Chunk {
                            chunk_id: $cid, chunk_order: $seq, text: $txt, embedding: vecf32($vec)
                        })
                        CREATE (c)-[:FROM_DOCUMENT]->(d)
                    """, {
                        "p": rel_path,
                        "cid": f"{rel_path}:chunk_{seq}",
                        "seq": seq,
                        "txt": c_text,
                        "vec": [float(x) for x in vec],
                    })
                    created_chunks += 1
            indexed_docs += 1

        pruned_docs = 0
        for old_path in list(db_hashes.keys()):
            is_managed = old_path in manifests or any(old_path.startswith(f + "/") for f in folders)
            if is_managed and old_path not in discovered_paths:
                self.gs.doc_graph.query("""
                    MATCH (d:Document {path: $p})
                    OPTIONAL MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d)
                    DETACH DELETE d, c
                """, {"p": old_path})
                pruned_docs += 1

        bridge_stats = self.gs.link_code_and_docs()
        return {
            "status": "SYNCED",
            "folders_scanned": folders,
            "root_manifests_checked": manifests,
            "indexed_docs": indexed_docs,
            "created_chunks": created_chunks,
            "pruned_docs": pruned_docs,
            "bridge_stats": bridge_stats,
        }
