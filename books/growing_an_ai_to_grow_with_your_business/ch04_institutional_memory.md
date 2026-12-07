<!-- books/growing_an_ai_to_grow_with_your_business/ch04_institutional_memory.md -->
# Chapter 4: Institutional Memory That Lasts — Short-Term Context vs. Official Records

## 1. Why Many AI Systems Either Forget Everything or Remember the Wrong Things
If you have ever used a standard AI tool for work, you have seen two frustrating memory failures:
* **Amnesia:** Every time you start a new session, you have to re-explain who your company is, what your pricing tiers are, and what you decided yesterday.
* **Memory Pollution:** When an AI *does* save chat history indiscriminately, an off-the-cuff brainstorm from Tuesday gets treated like an official company rule on Friday.

Your local kernel solves both problems by giving your apprentice **three distinct memory tiers**—just like a well-organized office keeps a notepad on the desk, a filing cabinet for past meeting summaries, and a locked binder for official policies.

## 2. The Three Memory Tiers in Your Workspace

| Memory Tier | Real-World Equivalent | How It Works Under the Hood | Can It Overwrite Official Policy? |
| :--- | :--- | :--- | :--- |
| **1. Short-Term Working Memory**<br>(`session_history` + rolling summary) | **The Notepad on Your Desk** | Keeps the last **12 turns** of your active conversation in view—and automatically compresses older turns into a running summary so marathon sessions never lose the plot. | **No.** Lives only in active session memory. |
| **2. Long-Term Episodic Memory**<br>(`conversation_episodes` in PostgreSQL 18) | **Past Meeting Minutes** | Stores searchable summaries of earlier sessions so when you revisit a topic weeks later, your apprentice remembers what you explored. | **No.** Tagged explicitly as unverified past conversation context. |
| **3. Verified Knowledge Graph**<br>(`docs/`, `books/`, `references/`, `src/`) | **The Official Company Binder** | Indexed via `sync` into FalkorDB (`document_rag_graph` & `codebase_guru`) with semantic chunking and `Code <-> Doc` bridges. | **Yes—this is your single source of truth.** |

## 3. How Follow-Ups Stay Natural Without Repeating Yourself
When you ask a quick follow-up like *"How does that apply to Tier 2 accounts?"* or *"Give me an analogy for that"*, two things happen automatically before your question reaches a specialist:
1. **Follow-Up Contextualization:** Short questions with pronouns (*"it"*, *"that"*, *"those"*) are expanded with the topic of your previous turn so the front desk routes accurately and retrieves the right documents.
2. **Scoped Memory Injection:** The chosen specialist receives your rolling session summary, recent conversation turns, and any relevant past episodes—allowing natural multi-turn back-and-forth while still requiring verified `docs/` citations for factual claims.

## 4. Keeping Your Company Binder Up to Date (`sync` & `doc`)
As your business grows, keeping your official knowledge base fresh takes two simple habits:
* **Adding or updating playbooks (`sync`):** Drop new Markdown SOPs, pricing sheets, or guides into `docs/` (or run `research <topic>` to add external briefs to `references/`) and type `sync`. The kernel checks SHA-256 file hashes so it only re-indexes files that actually changed—and automatically removes deleted files.
* **Documenting custom tools (`doc <symbol>`):** Whenever you or a developer add a new Python helper or workflow script to `src/kernel/`, running `doc <symbol>` (or `python -m scripts.update_kernel_docs`) writes a clean design note into `docs/kernel_notes/` and links it directly to the code.

## 5. Chapter 4 Hands-On Walkthrough
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and test how your apprentice handles multi-turn memory and live file updates:

1. **Have a 3-turn follow-up conversation:**
   * **Turn 1:** `What is our freshness guarantee for wholesale coffee bags?`
      * (Use Code-to-Docs Explainer Expert -- this one is the no-frills strictly from the books expert)
   * **Turn 2:** `What if a café asks for pre-ground coffee instead of whole beans?`
      * (Use Code-to-Docs Explainer Expert -- as before)
   * **Turn 3:** `Summarize those two rules in a quick checklist I can send to a new sales rep.`
      * (Use Code-to-Docs Explainer Expert -- as before)
   Notice how you never have to repeat *"Harborview Roasters"* or *"wholesale"*—your apprentice carries the context forward cleanly.
2. **Update a company file live:**
   Add a short note or policy section to `docs/tests/business_example.md`, save the file, and run `sync` in `KERNEL >`.
3. **Verify instant recall:**
   Ask a question about the new line you just added and confirm your apprentice cites `docs/tests/business_example.md` immediately.
4. **Export a shareable snapshot (`export docs`):**
   Run `export docs` to bundle your `books/` and `docs/guides/` chapters into clean, chunked Markdown files in `exports/` ready for review or backup.
