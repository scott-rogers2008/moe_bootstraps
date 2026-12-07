# src/kernel/experts/teacher_expert.py
import uuid
import hashlib
from datetime import date
from .base_expert import BaseMicroExpert
from kernel.memory.postgres_store import embed_doc_text

class TeacherExpert(BaseMicroExpert):
    """
    Level 0 Pedagogical Teacher & Reminder Expert (qwen3.5:9b):
    - Tracks active learning milestones in FalkorDB universal_life_matrix
    - Generates grounded spaced-repetition quizzes from verified code/docs/samples
    - Grades student answers objectively and logs AuditCertificates
    """

    def __init__(self, pg_store, graph_store, verifier):
        super().__init__("teacher_expert", pg_store, graph_store, verifier)
        self.active_quiz = None
        self.active_study = None
        self.goals = None

    def register_milestone(self, milestone_id: str, description: str, target_metric: str) -> str:
        clean_id = milestone_id.strip().lower().replace(" ", "_")
        self.gs.matrix_graph.query("""
            MERGE (g:Goal {id: $gid})
            SET g.description = $desc,
                g.target_metric = $metric,
                g.status = 'ACTIVE',
                g.updated_at = $today
        """, {
            "gid": clean_id,
            "desc": description,
            "metric": target_metric,
            "today": date.today().isoformat(),
        })
        return f"Milestone [{clean_id}] active."

    def get_progress_card(self) -> str:
        res = self.gs.matrix_graph.query("""
            MATCH (g:Goal) WHERE g.status = 'ACTIVE'
            OPTIONAL MATCH (g)-[:RECORDED_PERFORMANCE]->(p:PerformanceRecord)
            RETURN g.id, g.description, avg(p.score) AS avg_score, count(p) AS attempts
            ORDER BY g.id
        """)
        if not res.result_set:
            return "No active study milestones registered yet."
        lines = ["### 🎓 Active Learning & Spaced-Repetition Matrix"]
        for r in res.result_set:
            avg_s = f"{float(r[2]) * 100:.1f}%" if r[2] is not None else "untested"
            lines.append(f"- **`{r[0]}`**: {r[1]} *(Mastery: {avg_s}, Attempts: {int(r[3])})*")
        return "\n".join(lines)

    def start_quiz(self, topic: str, context_text: str, citation_id: str) -> str:
        profile = self.get_profile()
        prompt = f"""{profile['system_prompt']}

[VERIFIED SOURCE CONTEXT: {citation_id}]
{context_text}

[TOPIC]
{topic}

Generate ONE rigorous conceptual or code-tracing question strictly grounded in the context above.
End by asking the student for their answer. Do NOT reveal the answer yet.
"""
        question = self.generate(prompt, temperature=0.2)
        self.active_quiz = {
            "topic": topic,
            "question": question,
            "context": context_text,
            "citation_id": citation_id,
        }
        return f"{question}\n\n---\n🛡️ *Source Grounding: `{citation_id}` — Reply with your answer to be graded.*"

    def grade_active_quiz(self, student_answer: str) -> dict:
        if not self.active_quiz:
            return {"has_active_quiz": False, "output": "No active quiz to grade."}

        q_data = self.active_quiz
        profile = self.get_profile()
        grade_prompt = f"""{profile['system_prompt']}

[VERIFIED CONTEXT]
{q_data['context']}

[QUESTION]
{q_data['question']}

[STUDENT ANSWER]
{student_answer}

Evaluate accuracy, depth, and alignment with the verified context.
- Award full credit (0.90–1.0) when the student accurately captures the core principles and failure modes, even if they incorporate valid, consistent domain reasoning beyond the verbatim snippet.
- Only deduct points for factual errors, contradictions with the verified context, or missing core concepts.
Return ONLY a JSON block:
```json
{{
  "score": 0.85,
  "feedback": "Clear explanation of what was right and any missing nuance."
}}
```
"""
        raw = self.generate(grade_prompt, temperature=0.1)
        parsed = self.extract_json(raw)
        score = float(parsed.get("score", 0.5))
        feedback = parsed.get("feedback", raw)

        # Log performance record + cryptographic audit certificate in FalkorDB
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

        bkt_updates = []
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
        }

    def run(self, objective: str) -> dict:
        """
        Conversational Learning & Progress Coach:
        Reads live learner BKT mastery, roadmaps, and expert skill priorities from
        `universal_life_matrix` and discusses next steps naturally without forcing a quiz.
        """
        card = self.get_progress_card()
        tree = self.goals.fetch_roadmap_tree() if self.goals else ""
        exp_bkt = self.goals.format_expert_training_priorities() if self.goals else ""

        concept_lines = []
        if self.goals:
            c_res = self.goals.graph.query("""
                MATCH (c:Concept)
                RETURN c.topic, c.title, c.p_mastery, c.attempts, c.status
                ORDER BY c.topic ASC, c.step_order ASC
            """)
            for topic, title, pm, att, st in c_res.result_set:
                concept_lines.append(
                    f"- [{str(topic).strip('\"')}] {str(title).strip('\"')}: {float(pm)*100:.1f}% "
                    f"(attempts={int(att)}, status={str(st).strip('\"')})"
                )
        concepts_block = "\n".join(concept_lines) if concept_lines else "No BKT concept chains registered yet."

        coach_prompt = f"""You are a warm, insightful Learning & Growth Coach for this human-AI kernel.
Do NOT lock the user into a quiz or ask riddle-style test questions.
Using ONLY the live learner and kernel telemetry below, respond conversationally to the user's message:
- Summarize where their mastery is strongest and where the next frontier or gap sits.
- Mention relevant `:ExpertSkill` priorities if helpful.
- Suggest 1–2 natural next actions (`study <topic>`, `simplify <topic>`, `research <topic>`, or `quiz <topic>` if they want a mastery check).

[LIVE LEARNER & KERNEL MATRIX STATE]
{card}

[BKT CONCEPT CHAINS]
{concepts_block}

{tree}

{exp_bkt}

[USER MESSAGE]
{objective}
"""
        reply = self.generate(coach_prompt, temperature=0.25, think=False).strip()
        return {
            "expert_id": self.expert_id,
            "output": reply,
            "citations": ["universal_life_matrix"],
            "verification": {"passed": True},
        }

    def _fetch_ground_truth_for_path(self, evidence_path: str, fallback_topic: str) -> str:
        """Fetches verified text from FalkorDB matching `evidence_path` or `fallback_topic`."""
        try:
            res = self.gs.doc_graph.query("""
                MATCH (c:Chunk)-[:FROM_DOCUMENT]->(d:Document)
                WHERE toLower(d.path) CONTAINS toLower($epath)
                RETURN d.path, c.text
                ORDER BY c.chunk_order ASC LIMIT 3
            """, {"epath": evidence_path})
            parts = [f"[{str(dp).strip('\"')}]\n{str(ct)[:1200]}" for dp, ct in res.result_set]
            if parts:
                return "\n\n".join(parts)
        except Exception:
            pass

        try:
            q_vec = embed_doc_text(fallback_topic)
            d_res = self.gs.doc_graph.query("""
                CALL db.idx.vector.queryNodes('Chunk', 'embedding', 2, vecf32($vec))
                YIELD node, score
                MATCH (node)-[:FROM_DOCUMENT]->(d:Document)
                RETURN d.path, node.text
            """, {"vec": q_vec})
            return "\n\n".join(
                f"[{str(dp).strip('\"')}]\n{str(ct)[:1200]}" for dp, ct in d_res.result_set
            )
        except Exception:
            return ""

    def _bootstrap_concept_chain(self, topic: str) -> bool:
        """Decomposes grounded material into 3 atomic prerequisite :Concept nodes for BKT."""
        ctx = self._fetch_ground_truth_for_path(topic, topic)
        if not ctx or not self.goals:
            return False

        decomp_prompt = f"""Analyze the verified context below on '{topic}' and break it into 3 atomic, ordered learning concepts (from foundational to synthesis).
For each concept, provide:
- `id`: short snake_case slug
- `title`: concise concept name
- `rubric`: 1-sentence criterion of what the student must realize
- `evidence_path`: exact file path shown in brackets above where the student can explore this concept

[VERIFIED CONTEXT]
{ctx}

Return ONLY valid JSON:
```json
{{
  "concepts": [
    {{"id": "concept_1", "title": "...", "rubric": "...", "evidence_path": "..."}}
  ]
}}
```"""
        raw = self.generate(decomp_prompt, temperature=0.1)
        parsed = self.extract_json(raw)
        concepts = parsed.get("concepts", [])
        if not concepts:
            return False
        self.goals.register_concept_chain(topic, concepts)
        return True

    def start_study(self, topic: str = "") -> str:
        """Opens a non-quiz, collaborative exploration thread grounded in local/external docs and BKT."""
        if not self.goals:
            return "⚠️ `KernelGoalMatrix` is not attached to `TeacherExpert`."

        clean_topic = topic.strip()
        frontier = self.goals.get_frontier_concept(clean_topic) if clean_topic else self.goals.get_global_frontier()

        if not frontier and clean_topic:
            gt = self._fetch_ground_truth_for_path(clean_topic, clean_topic)
            if not gt and getattr(self, "librarian", None) is not None:
                self.librarian.fetch_and_index(clean_topic)
            created = self._bootstrap_concept_chain(clean_topic)
            if created:
                frontier = self.goals.get_frontier_concept(clean_topic)

        if not frontier:
            return (
                "🎓 **All tracked concepts are mastered (`P(L) >= 0.85`)** "
                "or no grounded documents were found. Pass `study <topic>` or `research <topic>` to explore something new!"
            )

        active_topic = frontier.get("topic") or clean_topic
        ground_truth = self._fetch_ground_truth_for_path(frontier["evidence_path"], active_topic)
        clean_epath = frontier["evidence_path"].strip("[] ")

        collab_prompt = f"""You are a collaborative Research & Learning Partner—NOT an exam proctor.
Do NOT quiz, interrogate, or demand a test answer.
Based on the verified material below:
1. Give a warm, clear 2–3 sentence orientation of **{frontier['title']}** and why it matters.
2. Point out one concrete connection or detail worth inspecting in `{clean_epath}`.
3. End with ONE open, natural conversational prompt inviting the user to share what they already know, what feels fuzzy, or which angle they want to explore next.

[VERIFIED CONTEXT]
{ground_truth[:1800]}
"""
        opener = self.generate(collab_prompt, temperature=0.25, think=False).strip()

        # Gentle exploration BKT update (no rigid quiz pressure)
        self.goals.update_concept_bkt(frontier["id"], demonstrated=True, p_transit=0.08)

        return (
            f"### 🌱 Exploring Together: `{frontier['title']}` *(Background Mastery: `{frontier['p_mastery']*100:.1f}%`)*\n\n"
            f"{opener}\n\n---\n"
            f"📂 **Reference:** `{clean_epath}` *(Ask follow-ups naturally, type `simplify <topic>` for an analogy, or `quiz <topic>` whenever you want a mastery check.)*"
        )

    def step_study(self, student_reply: str) -> str:
        """Evaluates evidence via BKT and either points to exploration artifacts or advances."""
        if not self.active_study:
            return "No active Socratic study session."

        if student_reply.strip().lower() in {"stop study", "exit study", "quit study"}:
            self.active_study = None
            return "🛑 Socratic study session paused. Your BKT mastery probabilities are saved in FalkorDB."

        state = self.active_study
        topic = state["topic"]
        concept = state["concept"]
        ground_truth = self._fetch_ground_truth_for_path(concept["evidence_path"], topic)

        # 1. Constrained LLM Evidence Extraction (structured JSON only)
        extract_prompt = f"""Compare the student's reply against the target rubric and ground truth.
Determine whether the student has genuinely internalized the core insight in their own words.

[CONCEPT]: {concept['title']}
[RUBRIC]: {concept['rubric']}
[GROUND TRUTH]:
{ground_truth[:1800]}

[STUDENT REPLY]:
{student_reply}

Return ONLY a JSON block:
```json
{{
  "demonstrated": false,
  "what_student_got_right": "Brief note on accurate intuition shown",
  "missing_insight": "What specific mechanism or connection they still need to discover"
}}
```"""
        parsed = self.extract_json(self.generate(extract_prompt, temperature=0.1))
        demonstrated = bool(parsed.get("demonstrated", False))
        got_right = parsed.get("what_student_got_right", "Good initial direction.")
        missing = parsed.get("missing_insight", concept["rubric"])

        # 2. Deterministic Bayesian Knowledge Tracing (BKT) Posterior Update
        bkt = self.goals.update_concept_bkt(concept["id"], demonstrated=demonstrated)
        p_prior = bkt.get("prior_mastery", concept["p_mastery"]) * 100
        p_post = bkt.get("posterior_mastery", p_prior) * 100

        # 3. Deterministic State Machine Transition
        if bkt.get("status") == "MASTERED":
            turn_id = uuid.uuid4().hex[:8]
            v_hash = hashlib.sha256(f"{concept['id']}||{student_reply}".encode("utf-8")).hexdigest()
            self.gs.matrix_graph.query("""
                CREATE (a:AuditCertificate {
                    id: $aid,
                    timestamp: $today,
                    verification_hash: $vhash,
                    source_citation: $cid,
                    pedagogical_rationale: $fb
                })
            """, {
                "aid": f"audit_{turn_id}",
                "today": date.today().isoformat(),
                "vhash": v_hash,
                "cid": concept["evidence_path"],
                "fb": f"BKT Mastered ({p_post:.1f}%): {concept['title']}",
            })

            self.active_study = None
            next_concept = self.goals.get_frontier_concept(topic)
            if next_concept:
                next_msg = self.start_study(topic)
                return (
                    f"### ✅ Concept Internalized: `{concept['title']}` (`{p_prior:.1f}%` → `{p_post:.1f}%`)\n"
                    f"*Audit Certificate `audit_{turn_id}` committed to FalkorDB.*\n\n"
                    f"{next_msg}"
                )
            return (
                f"### 🏆 Topic Mastered: `{topic}` (`{p_prior:.1f}%` → `{p_post:.1f}%`)\n"
                f"You have internalized every concept in this prerequisite chain! "
                f"*Audit Certificate `audit_{turn_id}` committed to FalkorDB.*"
            )

        # Not yet mastered -> Point to artifact & ask a single exploration question (no answer dump)
        nudge_prompt = f"""You are a Socratic Cognitive Tutor.
Do NOT give away the answer or lecture.
1. Briefly affirm what the student got right: {got_right}
2. Direct them to inspect `{concept['evidence_path']}` and ask ONE focused exploration question so they discover: {missing}

Output ONLY your short Socratic nudge (2-3 sentences max)."""
        nudge = self.generate(nudge_prompt, temperature=0.2).strip()
        self.active_study["stage"] = "EXPLORE_POINTER"
        return (
            f"### 🔎 Socratic Exploration (`{concept['title']}` | BKT Mastery: `{p_prior:.1f}%` → `{p_post:.1f}%`)\n\n"
            f"{nudge}\n\n---\n"
            f"📂 **Explore Artifact:** `{concept['evidence_path']}` *(or type `stop study` to pause)*"
        )
