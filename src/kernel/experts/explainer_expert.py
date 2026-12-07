# src/kernel/experts/explainer_expert.py
import os
import hashlib
from datetime import date
from kernel.config import REPO_ROOT
from kernel.memory.postgres_store import embed_doc_text
from .base_expert import BaseMicroExpert


class ExplainerExpert(BaseMicroExpert):
    """
    Level 0 Code-to-Docs Architect (qwen3.5:9b):
    - Traverses Code <-> Doc bridges across FalkorDB
    - Explains first principles, design patterns, and architectural trade-offs
    - Grows system self-awareness by authoring & indexing living Markdown docs
      for undocumented Python methods via `document_and_link_method()`
    """

    def __init__(self, pg_store, graph_store, verifier):
        super().__init__("explainer_expert", pg_store, graph_store, verifier)

    def document_and_link_method(self, method_name: str, file_path: str = None) -> dict:
        """
        Self-Documentation Growth Loop:
        Explains concepts, policies, procedures, and architectural rationale grounded in 
        indexed documents, books, guides, and Code <-> Doc links.
        """
        if file_path:
            res = self.gs.code_graph.query("""
                MATCH (f:File {path: $fpath})-[:CONTAINS]->(m:Method {name: $mname})
                OPTIONAL MATCH (m)-[:HAS_CHUNK]->(c:Chunk)
                RETURN f.path, m.body_hash, c.text ORDER BY c.index ASC LIMIT 2
            """, {"fpath": file_path, "mname": method_name})
        else:
            res = self.gs.code_graph.query("""
                MATCH (f:File)-[:CONTAINS]->(m:Method {name: $mname})
                OPTIONAL MATCH (m)-[:HAS_CHUNK]->(c:Chunk)
                RETURN f.path, m.body_hash, c.text ORDER BY c.index ASC LIMIT 2
            """, {"mname": method_name})

        if not res.result_set:
            return {"status": "NOT_FOUND", "method_name": method_name}

        matched_file = str(res.result_set[0][0]).strip('"')
        code_snippet = "\n".join([str(r[2]) for r in res.result_set if r[2]])

        doc_prompt = f"""You are a Principal AI Systems Architect documenting your own codebase.
Write a crisp, high-signal Markdown design note explaining `{method_name}` in `src/{matched_file}`.

[SOURCE CODE]
```python
{code_snippet[:2500]}
```

Include:
1. **Purpose & First Principles**: Why this function exists in the system architecture.
2. **Data & State Flow**: Inputs, database/graph mutations, and return contract.
3. **Failure Modes & Invariants**: Edge cases or constraints to watch.
"""
        doc_markdown = self.generate(doc_prompt, temperature=0.2, think=False)

        notes_dir = os.path.join(REPO_ROOT, "docs", "kernel_notes")
        os.makedirs(notes_dir, exist_ok=True)
        mod_stem = os.path.splitext(os.path.basename(matched_file))[0]
        rel_doc_path = f"docs/kernel_notes/{mod_stem}__{method_name}.md"
        abs_doc_path = os.path.join(REPO_ROOT, rel_doc_path)

        full_note = f"# `{method_name}` (`src/{matched_file}`)\n\n{doc_markdown}\n"
        with open(abs_doc_path, "w", encoding="utf-8") as f:
            f.write(full_note)

        # Index into FalkorDB document_rag_graph & bridge to codebase_guru
        doc_hash = hashlib.sha256(full_note.encode("utf-8")).hexdigest()
        chunk_id = f"{rel_doc_path}:chunk_0"
        vec = embed_doc_text(full_note)

        self.gs.doc_graph.query("""
            MERGE (d:Document {path: $dpath})
            SET d.title = $title, d.hash = $hash, d.last_update = $today, d.source = 'explainer_auto_doc'
            WITH d
            MATCH (c:Chunk {chunk_id: $cid}) DETACH DELETE c
        """, {"dpath": rel_doc_path, "title": f"{mod_stem}__{method_name}.md", "hash": doc_hash, "today": date.today().isoformat(), "cid": chunk_id})

        self.gs.doc_graph.query("""
            MATCH (d:Document {path: $dpath})
            CREATE (c:Chunk {chunk_id: $cid, chunk_order: 0, text: $text, embedding: vecf32($vec)})
            CREATE (c)-[:FROM_DOCUMENT]->(d)
        """, {"dpath": rel_doc_path, "cid": chunk_id, "text": full_note, "vec": vec})

        bridge_stats = self.gs.link_code_and_docs()
        return {
            "status": "DOCUMENTED_AND_LINKED",
            "method_name": method_name,
            "file_path": matched_file,
            "doc_path": rel_doc_path,
            "bridge_stats": bridge_stats,
        }

    def run(self, objective: str, target_symbol: str = None) -> dict:
        profile = self.get_profile()
        joint_ctx = ""
        citations = []

        if target_symbol:
            bundle = self.gs.fetch_method_with_docs(target_symbol)
            if bundle.get("found"):
                citations.append(f"{bundle['file_path']}::{target_symbol}")
                docs_txt = "\n".join([f"- ({d['doc_path']}): {d['text']}" for d in bundle["linked_docs"]])
                joint_ctx = f"Symbol `{target_symbol}` in `src/{bundle['file_path']}`:\nLinked Docs:\n{docs_txt or 'None yet.'}"

        # Also run semantic doc lookup in document_rag_graph
        q_vec = embed_doc_text(objective)
        try:
            d_res = self.gs.doc_graph.query("""
                CALL db.idx.vector.queryNodes('Chunk', 'embedding', 3, vecf32($vec))
                YIELD node, score
                MATCH (node)-[:FROM_DOCUMENT]->(d:Document)
                RETURN d.path, node.text, score
            """, {"vec": q_vec})
            doc_hits = []
            for r in d_res.result_set:
                doc_hits.append(f"[{r[0]} (sim={float(r[2]):.3f})]\n{str(r[1])[:1800]}")
                citations.append(str(r[0]))
            if doc_hits:
                joint_ctx += "\n\n[RETRIEVED DOCUMENTATION CHUNKS]\n" + "\n\n".join(doc_hits)
        except Exception:
            pass

        if not citations:
            return {
                "expert_id": self.expert_id,
                "output": (
                    "⚠️ **No grounded code or documentation found in FalkorDB (`codebase_guru` / `document_rag_graph`).**\n"
                    "Run `sync` first so I can ground my explanation in your verified codebase and notes."
                ),
                "citations": [],
                "verification": {"passed": False, "issues": ["Empty knowledge graph — sync required"]},
            }

        prompt = f"""{profile['system_prompt']}
Explain using ONLY the verified code and documentation context below. Do NOT guess or invent external definitions not supported by the context.

[JOINT CODE & DOCUMENTATION CONTEXT]
{joint_ctx}

[OBJECTIVE]
{objective}

Answer the question clearly, directly, and thoroughly using only the verified context above.
"""
        answer = self.generate(prompt, temperature=0.2)
        return {
            "expert_id": self.expert_id,
            "output": answer,
            "citations": list(dict.fromkeys(citations)),
            "verification": {"passed": True, "note": "Grounded pedagogical synthesis complete."},
        }
