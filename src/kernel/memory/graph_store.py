# src/kernel/memory/graph_store.py
import os
import re
import hashlib
from datetime import date
from falkordb import FalkorDB
from kernel.config import FALKOR_HOST, FALKOR_PORT


class GraphKernelStore:
    """
    Unified FalkorDB Graph Spine:
    - codebase_guru: (:File)-[:CONTAINS]->(:Method)-[:HAS_CHUNK]->(:Chunk)
    - document_rag_graph: (:Document)<-[:FROM_DOCUMENT]-(:Chunk)
    - universal_life_matrix: (:MicroExpert), (:Goal), (:AuditCertificate)
    - Cross-Graph Bridge: (:DocReference) linking Method nodes to Document chunks
    """

    def __init__(self, host: str = FALKOR_HOST, port: int = FALKOR_PORT):
        self.db = FalkorDB(host=host, port=port)
        self.code_graph = self.db.select_graph("codebase_guru")
        self.doc_graph = self.db.select_graph("document_rag_graph")
        self.matrix_graph = self.db.select_graph("universal_life_matrix")

    def link_code_and_docs(self) -> dict:
        """
        Scans Markdown chunks in document_rag_graph for references to Python files
        or method names indexed in codebase_guru, and creates (:DocReference) edges
        so the Code Expert & Explainer Expert share one connected map.
        """
        code_res = self.code_graph.query("""
            MATCH (f:File)-[:CONTAINS]->(m:Method)
            RETURN f.path AS file_path, m.name AS method_name, m.body_hash AS body_hash
        """)
        indexed_methods = []
        for row in code_res.result_set:
            indexed_methods.append({
                "file_path": str(row[0]).strip('"'),
                "method_name": str(row[1]).strip('"'),
                "body_hash": str(row[2]).strip('"'),
            })

        if not indexed_methods:
            return {"status": "NO_CODE_INDEXED", "links_created": 0}

        doc_res = self.doc_graph.query("""
            MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d:Document)
            RETURN d.path AS doc_path, c.chunk_id AS chunk_id, c.text AS text
        """)

        links_created = 0
        for d_row in doc_res.result_set:
            doc_path = str(d_row[0]).strip('"')
            chunk_id = str(d_row[1]).strip('"')
            chunk_text = str(d_row[2])

            for item in indexed_methods:
                file_base = os.path.basename(item["file_path"])
                method_name = item["method_name"]

                mentions_file = file_base in chunk_text or item["file_path"] in chunk_text
                mentions_method = len(method_name) > 4 and bool(
                    re.search(rf"\b{re.escape(method_name)}\b", chunk_text)
                )

                if mentions_file or mentions_method:
                    bridge_id = hashlib.sha256(
                        f"{item['file_path']}:{method_name}->{chunk_id}".encode("utf-8")
                    ).hexdigest()[:16]

                    self.code_graph.query("""
                        MATCH (f:File {path: $fpath})-[:CONTAINS]->(m:Method {name: $mname})
                        MERGE (b:DocReference {bridge_id: $bid})
                        SET b.doc_path = $dpath,
                            b.chunk_id = $cid,
                            b.match_type = $mtype,
                            b.synced_at = $today
                        MERGE (m)-[:DOCUMENTED_BY]->(b)
                    """, {
                        "fpath": item["file_path"],
                        "mname": method_name,
                        "bid": bridge_id,
                        "dpath": doc_path,
                        "cid": chunk_id,
                        "mtype": "METHOD_AND_FILE" if (mentions_file and mentions_method) else ("METHOD" if mentions_method else "FILE"),
                        "today": date.today().isoformat(),
                    })
                    links_created += 1

        return {"status": "SYNCED", "indexed_methods": len(indexed_methods), "links_created": links_created}

    def fetch_method_with_docs(self, method_name: str) -> dict:
        """
        Joint retrieval used by the Explainer & Code Experts: returns both the AST
        method metadata and any linked Markdown documentation chunks.
        """
        res = self.code_graph.query("""
            MATCH (f:File)-[:CONTAINS]->(m:Method {name: $mname})
            OPTIONAL MATCH (m)-[:DOCUMENTED_BY]->(b:DocReference)
            RETURN f.path, m.body_hash, collect(DISTINCT {doc_path: b.doc_path, chunk_id: b.chunk_id, type: b.match_type})
        """, {"mname": method_name})

        if not res.result_set:
            return {"found": False, "method_name": method_name}

        row = res.result_set[0]
        doc_refs = [d for d in row[2] if isinstance(d, dict) and d.get("doc_path")]
        doc_snippets = []
        for ref in doc_refs:
            c_res = self.doc_graph.query(
                "MATCH (c:Chunk {chunk_id: $cid}) RETURN c.text",
                {"cid": ref["chunk_id"]},
            )
            if c_res.result_set:
                doc_snippets.append({
                    "doc_path": ref["doc_path"],
                    "chunk_id": ref["chunk_id"],
                    "text": str(c_res.result_set[0][0])[:800],
                })

        return {
            "found": True,
            "file_path": row[0],
            "method_name": method_name,
            "body_hash": row[1],
            "linked_docs": doc_snippets,
        }
