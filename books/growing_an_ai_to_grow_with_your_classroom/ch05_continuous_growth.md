<!-- books/growing_an_ai_to_grow_with_your_classroom/ch05_continuous_growth.md -->
# Chapter 5: Continuous Pedagogical Growth — From Curriculum Design to Mastery

## 1. Growth Is the Key to Long-Term Classroom Success
In an active classroom, a lesson plan that worked smoothly last semester slowly goes out of date. Standards evolve, student questions reveal unexpected misconceptions, lab materials change, and your own instincts as an educator sharpen every term.

It is tempting to look for a quick fix to all the pressures of teaching, and plenty of tools market AI as a magic button that will suddenly automate lesson planning and grading overnight. Quick fixes and easy shortcuts are rarely the path to real learning—for teachers or for students. On the other hand, trying to rebuild an entire curriculum from scratch at once is exhausting and risky, and doing things the hard way just because they are hard is rarely the answer either. Sustainable progress comes from **small, repeatable learning loops** where every question, misconception, and refinement strengthens both your craft and your AI crew.

## 2. Study, Research, Quiz, Document, Explain, Refactor, Test, Deploy — Repeat
In your classroom workspace, continuous improvement follows an eight-step flywheel. Every step maps directly to a concrete habit in `KERNEL >`:

| Step | What Happens in Your Classroom | How You Do It in `KERNEL >` |
| :--- | :--- | :--- |
| **1. Study** | Spot a curriculum gap or student misconception and explore it conversationally. | Run `study <topic>` to open a grounded, non-quiz discussion on your next frontier. |
| **2. Research** | Gather trustworthy outside science, history, or pedagogy sources before teaching. | Run `research <topic>` to fetch and corroborate external briefs into `references/`. |
| **3. Quiz** | Check genuine understanding on your own schedule instead of passive reading. | Run `quiz <topic>` to verify recall and log a tamper-evident `AuditCertificate`. |
| **4. Document** | Turn validated insights into clear, permanent lesson plans and study guides. | Write or refine Markdown notes in `docs/` (or run `doc <symbol>` for code) and `sync`. |
| **5. Explain** | Translate complex topics into clear analogies any student can grasp. | Use `simplify <topic>` for plain-English analogies or ask `explainer_expert` for details. |
| **6. Refactor** | Refine how your AI routes questions and handles nuanced rubric edge cases. | Use `route_feedback <expert_id>` to steer the front desk and `sample` to curate better examples. |
| **7. Test** | Audit whether your changes actually helped—and catch weak spots early. | Run `inspect` and `progress` to check deterministic benchmarks, influence scores, and BKT mastery. |
| **8. Deploy** | Promote proven improvements into permanent local specialist skills. | Run `train <expert_id>` (or `spawn`) to compile high-influence examples into local weights. |

Once a cycle finishes, the newly deployed lesson notes and specialist skills become the starting baseline for your next **Study** loop.

## 3. Understanding What Is Working and Where Growth Is Needed
You cannot improve what you cannot see. Before adding new training examples or spawning custom specialists, your kernel gives you two built-in diagnostic views so you know whether **a learner** needs more practice on a concept or **an AI specialist** needs better training:

1. **Symmetric Mastery (`progress`):**
   * **Concept Mastery (`:Concept`):** Shows which curriculum concepts have reached solid mastery (`>= 85%`) versus where the next learning frontier sits.
   * **Crew Skill Mastery (`:ExpertSkill`):** Tracks each specialist's `grounded_execution` and `orchestrator`'s `intent_routing`. Whenever a specialist struggles or answers without verified citations across several turns, `progress` flags it as `NEEDS_TRAINING` so you know exactly where to add examples next.
2. **Causal Data Attribution (`inspect` & `growth_expert`):**
   * Not every training example you add helps. Behind the scenes, `GrowthAttributionExpert` uses influence functions (**LiSSA** and **TracIn**) to measure whether each stored example in `expert_training_samples` actually improved or hurt subsequent turns.
   * Examples that repeatedly hurt performance (`cumulative_influence < -0.5` after 3+ checks) are automatically deactivated (`is_active = FALSE`) so unhelpful habits never get baked into your models.

## 4. Growing as a Team
In a healthy classroom, growth is never one-sided. You do not just hand out a syllabus on Day 1 and walk away—you observe where questions arise, clarify misconceptions, and refine your materials term after term.

In your workspace, **growing as a team** happens through three everyday habits:
1. **Training the Front Desk (`route_feedback`):** Whenever a question gets routed to the wrong specialist, running `route_feedback <expert_id>` updates `orchestrator`'s vector routing profile and saves a new routing example—so your whole crew gets better at reading your intent.
2. **Curating Real Classroom Examples (`sample`):** When you encounter a nuanced rubric judgment or explanation style you want a specialist to follow consistently, record a clean `(prompt, target)` pair with `sample <expert_id> | <prompt> | <target>`. Influence scoring automatically filters out unhelpful examples over time.
3. **Keeping Educators in the Driver's Seat:** Your AI crew handles the heavy lifting—gathering outside briefs (`research`), translating dense ideas (`simplify`), checking code/doc consistency (`sync`), and tracking mastery (`progress`)—while *you* decide what becomes official curriculum, when to test recall (`quiz`), and how your students are supported.

## 5. Chapter 5 Hands-On Walkthrough: One Full Pedagogical Loop
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and experience a complete mini-cycle across the flywheel using Unit 4:

1. **Study & Research (`study` + `research`):**
   Explore a core concept from Unit 4—such as **turbidity** or **impervious surfaces**:
   ```text
   KERNEL > study turbidity
   ```
   *(If no local note exists yet, your coach will fetch an external brief automatically—or you can run `research turbidity water quality` directly.)*
2. **Explain & Verify Recall (`simplify` + `quiz`):**
   * Ask for a student-friendly mental model:
     ```text
     KERNEL > simplify turbidity
     ```
   * When you feel ready, run an opt-in mastery check:
     ```text
     KERNEL > quiz turbidity
     ```
3. **Document & Sync (`docs/` + `sync`):**
   Add a short student-friendly note or pre-lab tip in `docs/tests/lesson_plan_example.md` applying what you just explored, save the file, and run `sync`.
4. **Refactor & Audit Your Crew (`sample` + `progress` + `inspect`):**
   * Add a curated grading or explanation example under `explainer_expert`:
     ```text
     KERNEL > sample explainer_expert | What does high turbidity indicate in Wednesday's storm-drain sample? | Cite docs/tests/lesson_plan_example.md and references/dissolved_oxygen_water_quality.md, explaining clearly how suspended sediment clouds water and affects aquatic organisms.
     ```
   * Run `progress` and `inspect` to watch your updated `:Concept` mastery, your crew's `:ExpertSkill` scores, and your newly stored training sample appear in the live dashboard.
