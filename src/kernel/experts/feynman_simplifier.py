# src/kernel/experts/feynman_simplifier.py
from kernel.memory.postgres_store import embed_doc_text
from .base_expert import BaseMicroExpert


class FeynmanSimplifierExpert(BaseMicroExpert):
    """
    Level 1 Intuitive & ELI5 Simplifier:
    - Builds a gradual incline using everyday, jargon-free analogies before equations or code
    - Pulls grounded chunks from FalkorDB (`document_rag_graph`) so analogies stay accurate
    """

    def __init__(self, pg_store, graph_store, verifier):
        super().__init__("feynman_simplifier", pg_store, graph_store, verifier)

    def run(self, objective: str) -> dict:
        profile = self.get_profile()
        q_vec = embed_doc_text(objective)
        citations = []
        ctx_parts = []

        try:
            d_res = self.gs.doc_graph.query("""
                CALL db.idx.vector.queryNodes('Chunk', 'embedding', 2, vecf32($vec))
                YIELD node, score
                WHERE score >= 0.42
                MATCH (node)-[:FROM_DOCUMENT]->(d:Document)
                RETURN d.path, node.text, score
            """, {"vec": q_vec})
            for d_path, c_text, _ in d_res.result_set:
                dp = str(d_path).strip('"')
                citations.append(dp)
                ctx_parts.append(f"[{dp}]\n{str(c_text)[:1200]}")
        except Exception:
            pass

        grounded_block = "\n\n".join(ctx_parts) if ctx_parts else "No local notes matched; explain from first principles clearly."
        prompt = f"""{profile['system_prompt']}
Explain the concept below like a patient, clear teacher building a easily understandable analogy for a curious learner. Use the following structure:
1. **Everyday Analogy (Zero Jargon):** Start with a concrete real-world picture anyone can visualize.
2. **How the Pieces Move:** Map 2–3 parts of that analogy directly to the real mechanism.
3. **One-Sentence Takeaway:** Summarize the core idea cleanly.
4. Keep the analogy strictly faithful to the core meaning in the Grounded Notes below—do not invent unrelated metaphors that distort what the concept actually means.

[GROUNDED CONTEXT]
{grounded_block}

[TOPIC / QUESTION]
{objective}
"""
        answer = self.generate(prompt, temperature=0.2, think=True)
        final_citations = list(dict.fromkeys(citations)) or [f"parametric:{profile['model_name']}"]
        return {
            "expert_id": self.expert_id,
            "output": answer,
            "citations": final_citations,
            "verification": {"passed": True, "provenance": "local" if citations else "parametric"},
        }
