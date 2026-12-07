# src/kernel/experts/quiz_expert.py
from datetime import date
import hashlib
import uuid
from kernel.memory.postgres_store import embed_doc_text
from .base_expert import BaseMicroExpert


class QuizExpert(BaseMicroExpert):
    """
    Level 1 Active-Recall Assessor & Audit Specialist:
    - Generates grounded conceptual & code-tracing questions from verified chapters/code
    - Grades student answers rigorously against hidden ground truth
    - Mints cryptographic AuditCertificates in FalkorDB and updates background BKT P(L)
    """

    def __init__(self, pg_store, graph_store, verifier):
        super().__init__("quiz_expert", pg_store, graph_store, verifier)
        self.active_quiz = None
        self.goals = None

    def start_quiz(self, topic: str, source_context: str, citation_id: str) -> str:
        prompt = f"""You are a rigorous Assessment & Audit Specialist.
Generate ONE conceptual or code-tracing question strictly grounded in the context below.
End by asking the student for their answer. Do NOT reveal the answer yet.

[VERIFIED SOURCE CONTEXT: {citation_id}]
{source_context}

[TOPIC]
{topic}
"""
        question = self.generate(prompt, temperature=0.2, think=False).strip()
        self.active_quiz = {
            "topic": topic,
            "context": source_context,
            "citation_id": citation_id,
            "question": question,
        }
        return f"{question}\n\n---\n🛡️ *Source Grounding: `{citation_id}` — Reply with your answer to be graded.*"

    def grade_active_quiz(self, student_answer: str) -> dict:
        if not self.active_quiz:
            return {"has_active_quiz": False}

        q_data = self.active_quiz
        grade_prompt = f"""You are a rigorous Assessment & Audit Specialist grading a student's recall answer.
Compare the student's answer strictly against the verified source context.
Return ONLY valid JSON:
{{"score": 0.0, "passed": false, "feedback": "1-2 sentences citing what was right or missed"}}

[VERIFIED CONTEXT]
{q_data['context']}

[QUESTION ASKED]
{q_data['question']}

[STUDENT ANSWER]
{student_answer}
"""
        raw = self.generate(grade_prompt, temperature=0.1, think=True)
        parsed = self.extract_json(raw)
        score = max(0.0, min(1.0, float(parsed.get("score", 0.0))))
        feedback = parsed.get("feedback", raw.strip())

        turn_id = uuid.uuid4().hex[:8]
        v_hash = hashlib.sha256(f"{q_data['context']}||{feedback}".encode("utf-8")).hexdigest()
        self.gs.matrix_graph.query("""
            MERGE (g:Goal {id: $gid})
            ON CREATE SET g.description = $topic, g.status = 'ACTIVE'
            CREATE (p:PerformanceRecord {timestamp: $today, score: $score, feedback: $fb})
            CREATE (g)-[:RECORDED_PERFORMANCE]->(p)
            CREATE (a:AuditCertificate {
                id: $aid, timestamp: $today, verification_hash: $vhash,
                source_citation: $cid, pedagogical_rationale: $fb
            })
        """, {
            "gid": q_data["topic"].lower().replace(" ", "_")[:40],
            "topic": q_data["topic"],
            "today": date.today().isoformat(),
            "score": score,
            "fb": feedback[:500],
            "aid": f"audit_{turn_id}",
            "vhash": v_hash,
            "cid": q_data["citation_id"],
        })

        bkt_note = ""
        if self.goals:
            bkt_updates = self.goals.observe_concept_evidence(
                topic_or_path=q_data["citation_id"],
                demonstrated=(score >= 0.75),
                p_transit=0.25,
            )
            if bkt_updates:
                shifts = ", ".join(
                    f"`{u['concept_id']}` ({u['prior_mastery']*100:.0f}% → {u['posterior_mastery']*100:.0f}%)"
                    for u in bkt_updates
                )
                bkt_note = f"\n🧠 **Background BKT Updated:** {shifts}"

        self.active_quiz = None
        return {
            "has_active_quiz": True,
            "score": score,
            "citation_id": q_data["citation_id"],
            "output": (
                f"### 📊 Quiz Evaluation (`{score * 100:.1f}%`)\n"
                f"{feedback}\n\n"
                f"*Audit Certificate `audit_{turn_id}` committed to FalkorDB.*{bkt_note}"
            ),
            "verification": {"passed": True},
        }

    def run(self, objective: str) -> dict:
        if self.active_quiz:
            graded = self.grade_active_quiz(objective)
            return {
                "expert_id": self.expert_id,
                "output": graded["output"],
                "citations": [graded["citation_id"]],
                "verification": {"passed": True},
            }

        # 1. Exact/substring match in document_rag_graph
        d_res = self.gs.doc_graph.query("""
            MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d:Document)
            WHERE toLower(c.text) CONTAINS toLower($q) OR toLower(d.path) CONTAINS toLower($q)
            RETURN d.path, c.text LIMIT 1
        """, {"q": objective[:80]})

        # 2. Vector nearest-neighbor search in document_rag_graph
        if not d_res.result_set:
            try:
                q_vec = embed_doc_text(objective)
                d_res = self.gs.doc_graph.query("""
                    CALL db.idx.vector.queryNodes('Chunk', 'embedding', 1, vecf32($vec))
                    YIELD node, score
                    WHERE score >= 0.55
                    MATCH (node)-[:FROM_DOCUMENT]->(d:Document)
                    RETURN d.path, node.text
                """, {"vec": q_vec})
            except Exception:
                pass

        if d_res.result_set:
            doc_path, chunk_text = str(d_res.result_set[0][0]).strip('"'), str(d_res.result_set[0][1])
            quiz_msg = self.start_quiz(topic=objective, source_context=chunk_text[:1500], citation_id=doc_path)
            return {
                "expert_id": self.expert_id,
                "output": quiz_msg,
                "citations": [doc_path],
                "verification": {"passed": True},
            }

        # 3. Curated training exemplars fallback
        exemplars = self.fetch_relevant_exemplars(objective, limit=2)
        if exemplars:
            ctx = "\n".join([f"- {e['prompt_text']}: {e['target_text']}" for e in exemplars])
            quiz_msg = self.start_quiz(topic=objective, source_context=ctx, citation_id=exemplars[0]["sample_id"])
            return {
                "expert_id": self.expert_id,
                "output": quiz_msg,
                "citations": [e["sample_id"] for e in exemplars],
                "verification": {"passed": True},
            }

        return {
            "expert_id": self.expert_id,
            "output": f"⚠️ No grounded chapters, notes, or references found for `{objective}`. Run `sync` or `research {objective}` first!",
            "citations": [],
            "verification": {"passed": False},
        }
