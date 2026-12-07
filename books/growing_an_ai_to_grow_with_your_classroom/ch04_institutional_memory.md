<!-- books/growing_an_ai_to_grow_with_your_classroom/ch04_institutional_memory.md -->
# Chapter 4: Institutional Memory Across Semesters — Lesson Plans vs. Live Discussions

## 1. Why Many AI Systems Either Forget Everything or Remember the Wrong Things
If you have ever used a standard AI tool for lesson planning, you have seen two frustrating memory failures:
* **Amnesia:** Every time you open a new chat, you have to re-explain your grade level, class pacing, lab safety rules, and grading rubrics from scratch.
* **Memory Pollution:** When an AI *does* save chat history indiscriminately, an off-the-cuff brainstorming idea from Tuesday gets treated like an official syllabus requirement on Friday.

Your local kernel solves both problems by giving your assistant **three distinct memory tiers**—just like a well-organized classroom keeps a scratchpad on the teacher's desk, a folder of past planning notes, and a master curriculum binder for official policies and rubrics.

## 2. The Three Memory Tiers in Your Classroom Workspace

| Memory Tier | Classroom Equivalent | How It Works Under the Hood | Can It Overwrite Your Syllabus? |
| :--- | :--- | :--- | :--- |
| **1. Short-Term Working Memory**<br>(`session_history` + rolling summary) | **The Scratchpad on Your Desk** | Keeps the last **12 turns** of your active planning conversation in view—and automatically compresses older turns into a running summary so long prep sessions never lose the thread. | **No.** Lives only in active session memory. |
| **2. Long-Term Episodic Memory**<br>(`conversation_episodes` in PostgreSQL 18) | **Past Unit-Planning Notes** | Stores searchable summaries of earlier sessions so when you return to a unit next semester, your assistant remembers what you explored. | **No.** Tagged explicitly as unverified past conversation context. |
| **3. Verified Knowledge Graph**<br>(`books/`, `docs/`, `references/`, `src/`) | **The Master Curriculum Binder** | Indexed via `sync` into FalkorDB (`document_rag_graph` & `codebase_guru`) with semantic chunking and `Code <-> Doc` bridges. | **Yes—this is your single source of truth.** |

## 3. How Follow-Ups Stay Natural Without Repeating Yourself
When you ask a quick follow-up like *"What accommodations apply to that activity?"* or *"Give me an analogy for students"*, two things happen automatically before your question reaches a specialist:
1. **Follow-Up Contextualization:** Short questions with pronouns (*"it"*, *"that"*, *"those"*) are expanded with the topic of your previous turn so the front desk routes accurately and retrieves the right lesson plan chunks.
2. **Scoped Memory Injection:** The chosen specialist receives your rolling session summary, recent conversation turns, and any relevant past episodes—allowing natural multi-turn lesson prep while still requiring verified `docs/` citations for factual rules and rubrics.

## 4. Keeping Your Curriculum Binder Current (`sync` & `doc`)
Across a school year, keeping your official course knowledge base fresh takes two simple habits:
* **Adding or updating units (`sync`):** Drop new Markdown lesson plans, rubrics, or study guides into `docs/` (or run `research <topic>` to add external background briefs to `references/`) and type `sync`. The kernel checks SHA-256 file hashes so it only re-indexes files that actually changed—and automatically removes deleted files.
* **Documenting custom classroom tools (`doc <symbol>`):** Whenever you or a developer add a custom helper script to `src/kernel/`, running `doc <symbol>` (or `python -m scripts.update_kernel_docs`) writes a clear design note into `docs/kernel_notes/` and links it directly to the code.

## 5. Chapter 4 Hands-On Walkthrough
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and test how your assistant handles multi-turn lesson prep and live file updates:

1. **Have a 3-turn follow-up conversation:**
   * **Turn 1:** `What are the three water-quality indicators students measure in Unit 4?`
      *(Use Code-to-Docs Explainer Expert—the no-frills strictly-from-your-files specialist.)*
   * **Turn 2:** `Which class period do they run that lab, and what safety gear is required?`
   * **Turn 3:** `Summarize those lab expectations in a short checklist I can project on the board Wednesday morning.`
   Notice how you never have to repeat *"Unit 4"* or *"8th Grade Earth & Environmental Science"*—your assistant carries the context forward cleanly.
2. **Update a lesson plan live:**
   Add a short homework reminder or extra-credit note to `docs/tests/lesson_plan_example.md`, save the file, and run `sync` in `KERNEL >`.
3. **Verify instant recall:**
   Ask a question about the new line you just added and confirm your assistant cites `docs/tests/lesson_plan_example.md` immediately.
4. **Export a shareable snapshot (`export docs`):**
   Run `export docs` to bundle your `books/` and `docs/guides/` chapters into clean, chunked Markdown files in `exports/` ready for review or backup.
