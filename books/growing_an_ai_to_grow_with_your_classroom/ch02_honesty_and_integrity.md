<!-- books/growing_an_ai_to_grow_with_your_classroom/ch02_honesty_and_integrity.md -->
# Chapter 2: "I Don't Know" Is a Teaching Moment — Grounding & Academic Integrity

## 1. Why Fluent Guessing Undermines Classroom Trust
Most AI tools are trained to sound helpful no matter what. If a student or co-teacher asks whether your unit includes a field trip permission slip or a specific lab chemical—and your lesson plan says nothing about it—a standard chatbot will often invent a plausible-sounding answer rather than admit a gap. In a classroom, a confident guess about safety rules, grading policies, or curriculum standards erodes trust and models the exact opposite of scholarly integrity.

Your local teaching assistant is built around a better standard: **an honest "I don't have that in our course materials" is far more valuable than a smooth guess.**

## 2. Three Layers of Honesty in Your Classroom Workspace
To keep your assistant grounded as you build units across the semester, the system separates **verified course records**, **outside research**, and **casual conversation** into strict lanes:

| Information Lane | Where It Lives | How Your Assistant Treats It |
| :--- | :--- | :--- |
| **1. Syllabi, Lesson Plans & Guides** | `books/` and `docs/` (indexed via `sync`) | **Primary Ground Truth.** Every factual answer about your class must cite the exact file where the rule, rubric, or objective appears. |
| **2. Corroborated Outside Research** | `references/` (saved via `research <topic>`) | **Verified External Knowledge.** Pulled from independent sources (Wikipedia, arXiv, Crossref) with clickable source links before indexing. |
| **3. Casual Chat & Analogies** | Short-term `session_history` & `conversation_episodes` | **Helpful Context, Never Official Policy.** Remembers your active lesson-prep thread without ever overwriting your syllabus or poisoning model training. |

## 3. Seeing Refusal, Verification, and Co-Authoring in Action
When you ask a question that isn't covered in your `books/`, `docs/`, or `references/` folders:
1. **Strict Grounding (`ExplainerExpert` & `CodeExpert`):** If your local knowledge graph has no matching documents—or if you ask about a lab procedure, due date, or policy not written in your files—the specialist refuses to invent details and tells you what is missing.
2. **Transparent Intuition (`FeynmanSimplifierExpert`):** When you ask for a student-friendly analogy of a general concept (like *watershed divide* or *Bayesian Knowledge Tracing*) that isn't in your local folder yet, the simplifier uses its general training to build an everyday mental model—and explicitly labels the citation `parametric:qwen3.5:9b` so you always know it came from general knowledge rather than your syllabus.
3. **Never Auto-Saving Unverified Chat:** Even when an analogy is great, the kernel **never** automatically writes its own unverified replies into `docs/` or your training set. New facts only become permanent memory when *you* add a file to `books/`, `docs/`, or `references/` and run `sync`, or run `research <topic>`.
4. **Help Co-Writing Guides:** While your assistant will not invent curriculum documents on its own (because of the risk of introducing falsehoods), it will work alongside you to refine your lesson notes, check clarity, and make study guides easier for students to follow.

## 4. Chapter 2 Hands-On Walkthrough: Testing Boundaries & Adding Research
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and test your assistant's integrity using the Unit 4 Watershed lesson plan (`docs/tests/lesson_plan_example.md`) from Chapter 1:

1. **Test a Missing Policy (Refusal Gate):**
   Ask about something that does **not** exist in `lesson_plan_example.md`:
   ```text
   KERNEL > What bus permission slip deadline and chemical disposal protocol are listed in Unit 4?
   ```
   *(If the front desk asks who should handle it, pick `Code-to-Docs Explainer Expert`, or run `route_feedback explainer_expert` afterward.)* Notice that instead of inventing school bus rules, it sticks strictly to what is written in `docs/tests/lesson_plan_example.md`.
2. **Pull Real Outside Research (`research`):**
   Suppose you want background references on water-quality indicators saved into your permanent teaching library:
   ```text
   KERNEL > research dissolved oxygen water quality
   ```
   Watch `Research & Reference Librarian` fetch external summaries and papers, save a clean Markdown brief to `references/dissolved_oxygen_water_quality.md`, and index it into your knowledge graph automatically.
3. **Verify the New Knowledge:**
   Open `references/dissolved_oxygen_water_quality.md` to inspect the source URLs, then ask a follow-up question in `KERNEL >` and check that the `Citations` footer now points to your new reference file.
