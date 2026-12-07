# src/kernel/memory/goal_matrix.py
from datetime import date


class KernelGoalMatrix:
    """
    Level 0 Curriculum & Growth Matrix (FalkorDB `universal_life_matrix`):
    Preserves your structured multi-step learning roadmaps (`HAS_STEP`),
    spaced-repetition quiz telemetry (`RECORDED_PERFORMANCE`), and pillar tracking.
    """

    PILLARS = {
        "CRAFT": "Software architecture, AI systems, data attribution, and coding mastery.",
        "INNER_PEACE": "First-principles understanding, clear mental models, and reflective writing.",
        "RHYTHM": "Daily spaced-repetition habits, review cadence, and steady iteration.",
    }

    def __init__(self, graph_store):
        self.graph = graph_store.matrix_graph
        self.initialize_pillars()

    def initialize_pillars(self):
        for pid, desc in self.PILLARS.items():
            self.graph.query("""
                MERGE (p:Pillar {id: $pid})
                SET p.name = $name, p.description = $desc
            """, {"pid": pid, "name": pid.replace("_", " ").title(), "desc": desc})

    def register_plan(self, plan_id: str, pillar: str, description: str, steps: list[str]) -> str:
        clean_id = plan_id.strip().lower().replace(" ", "_")
        clean_pillar = pillar.upper().strip() if pillar.upper().strip() in self.PILLARS else "CRAFT"

        self.graph.query("""
            MATCH (p:Pillar {id: $pillar})
            MERGE (g:Goal {id: $gid})
            SET g.description = $desc, g.status = 'ACTIVE', g.updated_at = $today
            MERGE (g)-[:FALLS_UNDER]->(p)
        """, {"pillar": clean_pillar, "gid": clean_id, "desc": description, "today": date.today().isoformat()})

        for idx, step_desc in enumerate(steps):
            step_id = f"{clean_id}_step_{idx + 1}"
            self.graph.query("""
                MATCH (parent:Goal {id: $pid})
                MERGE (child:Goal {id: $sid})
                SET child.description = $desc, child.status = 'ACTIVE', child.step_order = $order, child.type = 'PLAN_STEP'
                MERGE (parent)-[r:HAS_STEP]->(child)
                SET r.sequence = $order
            """, {"pid": clean_id, "sid": step_id, "desc": step_desc, "order": idx + 1})

        return f"✅ Roadmap [{clean_id}] registered under {clean_pillar} with {len(steps)} milestones."

    def record_turn_score(self, goal_id: str, score: float, complexity: float, feedback: str):
        clean_id = goal_id.strip().lower().replace(" ", "_")
        self.graph.query("""
            MERGE (g:Goal {id: $gid})
            ON CREATE SET g.description = $gid, g.status = 'ACTIVE'
            CREATE (e:PerformanceRecord {
                timestamp: $today, score: $score, complexity: $comp, feedback: $fb
            })
            CREATE (g)-[:RECORDED_PERFORMANCE]->(e)
        """, {
            "gid": clean_id,
            "today": date.today().isoformat(),
            "score": float(score),
            "comp": float(complexity),
            "fb": feedback[:500],
        })

    def fetch_roadmap_tree(self) -> str:
        res = self.graph.query("""
            MATCH (g:Goal)
            WHERE g.status = 'ACTIVE'
            OPTIONAL MATCH (parent:Goal)-[:HAS_STEP]->(g)
            WITH g, parent
            WHERE parent IS NULL
            OPTIONAL MATCH (g)-[:HAS_STEP]->(s:Goal)
            OPTIONAL MATCH (g)-[:RECORDED_PERFORMANCE]->(pg:PerformanceRecord)
            RETURN g.id, g.description, avg(pg.score),
                    collect({order: s.step_order, id: s.id, desc: s.description, status: s.status}) AS steps
            ORDER BY g.id
        """)

        if not res.result_set:
            return "No active learning roadmaps registered yet. Use `plan <topic>` to create one."

        lines = ["### 🗺️ Mutual-Growth Curriculum & Spaced-Repetition Matrix"]
        for gid, desc, avg_score, steps in res.result_set:
            mastery = f"{float(avg_score) * 100:.1f}%" if avg_score is not None else "new"
            lines.append(f"\n**Roadmap `{gid}`** *(Mastery: {mastery})*: {desc}")
            valid_steps = sorted([st for st in steps if st.get("id")], key=lambda x: x.get("order") or 0)
            for st in valid_steps:
                icon = "✅" if st.get("status") == "COMPLETE" else "⏳"
                lines.append(f"  {st['order']}. {icon} `{st['id']}` — {st['desc']}")
        return "\n".join(lines)

    def register_concept_chain(self, topic: str, concepts: list[dict]) -> str:
        """
        Registers an ordered prerequisite chain of atomic :Concept nodes in `universal_life_matrix`
        for Bayesian Knowledge Tracing (BKT) and Socratic exploration.
        Each item in `concepts`: {"id": str, "title": str, "rubric": str, "evidence_path": str}
        """
        clean_topic = topic.strip().lower().replace(" ", "_")
        prev_cid = None
        for idx, c in enumerate(concepts):
            cid = f"{clean_topic}__{c['id'].strip().lower().replace(' ', '_')}"
            self.graph.query("""
                MERGE (n:Concept {id: $cid})
                ON CREATE SET n.p_mastery = 0.25, n.attempts = 0
                SET n.topic = $topic,
                    n.title = $title,
                    n.rubric = $rubric,
                    n.evidence_path = $epath,
                    n.step_order = $order,
                    n.status = CASE WHEN n.p_mastery >= 0.85 THEN 'MASTERED' ELSE 'LEARNING' END
            """, {
                "cid": cid,
                "topic": clean_topic,
                "title": c["title"],
                "rubric": c["rubric"],
                "epath": c["evidence_path"],
                "order": idx + 1,
            })
            if prev_cid:
                self.graph.query("""
                    MATCH (a:Concept {id: $prev}), (b:Concept {id: $curr})
                    MERGE (a)-[:PREREQUISITE_FOR]->(b)
                """, {"prev": prev_cid, "curr": cid})
            prev_cid = cid
        return f"Registered {len(concepts)} BKT concept nodes for topic `{clean_topic}`."

    def get_frontier_concept(self, topic: str) -> dict | None:
        """
        Finds the next unmastered :Concept (`p_mastery < 0.85`) for `topic` whose
        prerequisites are all mastered (`p_mastery >= 0.85`).
        """
        clean_topic = topic.strip().lower().replace(" ", "_")
        res = self.graph.query("""
            MATCH (c:Concept {topic: $topic})
            WHERE c.p_mastery < 0.85
            OPTIONAL MATCH (pre:Concept)-[:PREREQUISITE_FOR]->(c)
            WITH c, collect(pre.p_mastery) AS pre_scores
            WHERE ALL(s IN pre_scores WHERE s >= 0.85)
            RETURN c.id, c.title, c.rubric, c.evidence_path, c.p_mastery, c.attempts
            ORDER BY c.step_order ASC LIMIT 1
        """, {"topic": clean_topic})
        if not res.result_set:
            return None
        cid, title, rubric, epath, p_m, attempts = res.result_set[0]
        return {
            "id": str(cid).strip('"'),
            "title": str(title).strip('"'),
            "rubric": str(rubric).strip('"'),
            "evidence_path": str(epath).strip('"'),
            "p_mastery": float(p_m),
            "attempts": int(attempts),
        }

    def update_concept_bkt(
        self,
        concept_id: str,
        demonstrated: bool,
        p_transit: float = 0.25,
        p_slip: float = 0.10,
        p_guess: float = 0.20,
    ) -> dict:
        """
        Deterministic Bayesian Knowledge Tracing (BKT) posterior mastery update.
        """
        res = self.graph.query(
            "MATCH (c:Concept {id: $cid}) RETURN c.p_mastery, c.attempts",
            {"cid": concept_id},
        )
        if not res.result_set:
            return {"status": "NOT_FOUND", "concept_id": concept_id}

        p_l, attempts = float(res.result_set[0][0]), int(res.result_set[0][1])
        if demonstrated:
            num = p_l * (1.0 - p_slip)
            den = num + (1.0 - p_l) * p_guess
        else:
            num = p_l * p_slip
            den = num + (1.0 - p_l) * (1.0 - p_guess)

        p_given_obs = num / den if den > 0 else p_l
        p_next = min(0.999, p_given_obs + (1.0 - p_given_obs) * p_transit)
        new_status = "MASTERED" if p_next >= 0.85 else "LEARNING"

        self.graph.query("""
            MATCH (c:Concept {id: $cid})
            SET c.p_mastery = $pnext,
                c.attempts = $att,
                c.status = $status,
                c.updated_at = $today
        """, {
            "cid": concept_id,
            "pnext": round(p_next, 4),
            "att": attempts + 1,
            "status": new_status,
            "today": date.today().isoformat(),
        })
        return {
            "concept_id": concept_id,
            "prior_mastery": round(p_l, 4),
            "posterior_mastery": round(p_next, 4),
            "status": new_status,
            "attempts": attempts + 1,
        }

    def observe_concept_evidence(
        self,
        topic_or_path: str,
        demonstrated: bool,
        p_transit: float = 0.25,
    ) -> list[dict]:
        """
        Background BKT observer: matches active :Concept nodes by topic or evidence_path
        and updates their posterior mastery probabilities silently.
        """
        needle = topic_or_path.strip().lower()
        if not needle:
            return []

        res = self.graph.query("""
            MATCH (c:Concept)
            WHERE toLower(c.topic) CONTAINS $needle
               OR toLower(c.evidence_path) CONTAINS $needle
               OR toLower(c.title) CONTAINS $needle
            RETURN c.id
            ORDER BY c.step_order ASC LIMIT 2
        """, {"needle": needle})

        updates = []
        for row in res.result_set:
            cid = str(row[0]).strip('"')
            updates.append(
                self.update_concept_bkt(cid, demonstrated=demonstrated, p_transit=p_transit)
            )
        return updates

    def get_global_frontier(self) -> dict | None:
        """Finds the lowest-mastery unlocked :Concept across ALL topics for on-demand `study`."""
        res = self.graph.query("""
            MATCH (c:Concept)
            WHERE c.p_mastery < 0.85
            OPTIONAL MATCH (pre:Concept)-[:PREREQUISITE_FOR]->(c)
            WITH c, collect(pre.p_mastery) AS pre_scores
            WHERE ALL(s IN pre_scores WHERE s >= 0.85)
            RETURN c.id, c.topic, c.title, c.rubric, c.evidence_path, c.p_mastery, c.attempts
            ORDER BY c.p_mastery ASC, c.step_order ASC LIMIT 1
        """)
        if not res.result_set:
            return None
        cid, topic, title, rubric, epath, p_m, attempts = res.result_set[0]
        return {
            "id": str(cid).strip('"'),
            "topic": str(topic).strip('"'),
            "title": str(title).strip('"'),
            "rubric": str(rubric).strip('"'),
            "evidence_path": str(epath).strip('"'),
            "p_mastery": float(p_m),
            "attempts": int(attempts),
        }

    def update_expert_skill_bkt(
        self,
        expert_id: str,
        skill_id: str,
        demonstrated: bool,
        p_transit: float = 0.15,
        p_slip: float = 0.08,
        p_guess: float = 0.15,
    ) -> dict:
        """
        Symmetric Bayesian Knowledge Tracing (BKT) for Micro-Experts:
        Tracks each expert's mastery probability P(L) over concrete operational skills.
        """
        clean_eid = expert_id.strip().lower()
        clean_sid = f"{clean_eid}__{skill_id.strip().lower().replace(' ', '_')}"

        res = self.graph.query(
            "MATCH (s:ExpertSkill {id: $sid}) RETURN s.p_mastery, s.attempts",
            {"sid": clean_sid},
        )
        if res.result_set:
            p_l, attempts = float(res.result_set[0][0]), int(res.result_set[0][1])
        else:
            p_l, attempts = 0.35, 0

        if demonstrated:
            num = p_l * (1.0 - p_slip)
            den = num + (1.0 - p_l) * p_guess
        else:
            num = p_l * p_slip
            den = num + (1.0 - p_l) * (1.0 - p_guess)

        p_given_obs = num / den if den > 0 else p_l
        p_next = min(0.999, p_given_obs + (1.0 - p_given_obs) * p_transit)
        status = (
            "MASTERED"
            if p_next >= 0.85
            else ("NEEDS_TRAINING" if (p_next < 0.65 and attempts + 1 >= 3) else "LEARNING")
        )

        self.graph.query("""
            MERGE (e:MicroExpert {id: $eid})
            MERGE (s:ExpertSkill {id: $sid})
            SET s.expert_id = $eid,
                s.skill = $skill,
                s.p_mastery = $pnext,
                s.attempts = $att,
                s.status = $status,
                s.updated_at = $today
            MERGE (e)-[:HAS_SKILL]->(s)
        """, {
            "eid": clean_eid,
            "sid": clean_sid,
            "skill": skill_id.strip().lower(),
            "pnext": round(p_next, 4),
            "att": attempts + 1,
            "status": status,
            "today": date.today().isoformat(),
        })

        return {
            "expert_id": clean_eid,
            "skill": skill_id,
            "prior_mastery": round(p_l, 4),
            "posterior_mastery": round(p_next, 4),
            "status": status,
            "attempts": attempts + 1,
        }

    def fetch_expert_bkt_report(self) -> list[dict]:
        """Returns all tracked expert skill mastery scores for `inspect_self()`."""
        res = self.graph.query("""
            MATCH (e:MicroExpert)-[:HAS_SKILL]->(s:ExpertSkill)
            RETURN e.id, s.skill, s.p_mastery, s.attempts, s.status
            ORDER BY s.p_mastery ASC, e.id ASC
        """)
        return [
            {
                "expert_id": str(r[0]).strip('"'),
                "skill": str(r[1]).strip('"'),
                "p_mastery": float(r[2]),
                "attempts": int(r[3]),
                "status": str(r[4]).strip('"'),
            }
            for r in res.result_set
        ]

    def format_expert_training_priorities(self) -> str:
        """Formats a Markdown summary of expert skills that need more samples or LoRA training."""
        skills = self.fetch_expert_bkt_report()
        if not skills:
            return "### 🤖 Expert Skill Mastery (BKT)\nNo expert turns observed yet."

        lines = ["### 🤖 Expert Skill Mastery (Symmetric BKT)"]
        for s in skills:
            badge = "✅" if s["status"] == "MASTERED" else ("⚠️" if s["status"] == "NEEDS_TRAINING" else "📈")
            hint = f" → *Curate `sample {s['expert_id']} | ...` & run `train {s['expert_id']}`*" if s["status"] == "NEEDS_TRAINING" else ""
            lines.append(
                f"- {badge} **`{s['expert_id']}`** (`{s['skill']}`): `{s['p_mastery']*100:.1f}%` "
                f"*(Attempts: {s['attempts']}, Status: `{s['status']}`)*{hint}"
            )
        return "\n".join(lines)

    def format_concept_bkt_report(self) -> str:
        """Formats human :Concept BKT mastery probabilities for `progress`."""
        res = self.graph.query("""
            MATCH (c:Concept)
            RETURN c.topic, c.title, c.p_mastery, c.attempts, c.status
            ORDER BY c.topic ASC, c.step_order ASC
        """)
        if not res.result_set:
            return "### 🧠 Concept Mastery (Human BKT)\nNo BKT concept chains registered yet. Run `study <topic>` to start one."

        lines = ["### 🧠 Concept Mastery (Human BKT)"]
        for topic, title, pm, att, st in res.result_set:
            t_clean = str(topic).strip('"')
            title_clean = str(title).strip('"')
            status_clean = str(st).strip('"')
            badge = "✅" if status_clean == "MASTERED" else "📈"
            lines.append(
                f"- {badge} **`{t_clean}`** — {title_clean}: `{float(pm)*100:.1f}%` "
                f"*(Attempts: {int(att)}, Status: `{status_clean}`)*"
            )
        return "\n".join(lines)
