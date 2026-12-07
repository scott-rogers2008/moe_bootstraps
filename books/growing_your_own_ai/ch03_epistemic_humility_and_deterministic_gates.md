<!-- books/growing_your_own_ai/ch03_epistemic_humility_and_deterministic_gates.md -->
# Chapter 3: Epistemic Humility & Deterministic Guardrails

## 1. Why Small Local Models Bluff Without Guardrails
Compact local models (`3B` and `9B`) are fast, private, and ideal for iterative growth—but left unconstrained, any autoregressive language model will cheerfully invent plausible-sounding answers when its retrieval context is empty.

In a system meant to grow alongside your understanding, **a confident hallucination is worse than silence**. Chapter 3 establishes the hard deterministic boundaries that prevent the kernel from bluffing before we ever touch fine-tuning weights.

## 2. Structural Refusal: Zero Citations = Zero Speculation
Both `CodeExpert` (`src/kernel/experts/code_expert.py`) and `ExplainerExpert` (`src/kernel/experts/explainer_expert.py`) enforce an explicit pre-generation gate:
* **Empty Graph Gate:** If `search_code_graph()` or `document_rag_graph` returns zero grounded chunks (for example, on a fresh database before `sync`), the expert short-circuits immediately in Python and prompts you to run `sync` rather than calling the LLM.
* **Unknown-Term Grounding:** When retrieved chunks exist (`sync` has run) but you ask about a fabricated concept—such as *"Explain how Hulk economics changes with code refactoring"*—the expert refuses to invent a definition for `"Hulk economics"` and restricts its answer strictly to the grounded mechanics present in your notes (such as `sync_codebase`'s SHA-256 delta hashing).

## 3. The Four Deterministic Gates (`DeterministicVerifier`)
Even when an expert *does* have valid context, its outputs must pass deterministic checks in `src/kernel/verifier.py` before being trusted or persisted:

| Gate Method | What It Enforces | Why Probabilistic Checks Fail Here |
| :--- | :--- | :--- |
| **`verify_python_syntax()`** | Parses generated code with Python's `ast.parse()` and extracts top-level symbol definitions. | A 3B model can drop a colon or mis-indent a block while sounding confident; `ast.parse()` catches 100% of syntax errors in microseconds. |
| **`verify_opencypher_query()`** | Enforces mandatory `vecf32(...)` casting on FalkorDB vector index calls and blocks `DROP GRAPH` / `FLUSHALL`. | FalkorDB rejects raw float arrays in vector queries, and destructive graph commands must never execute unchecked. |
| **`verify_influence_math()`** | Verifies that $(H + \lambda I)v$ reconstructs $g_{\text{test}}$ within `< 5%` relative residual error. | Prevents noisy or unconverged LiSSA iterations from corrupting sample influence scores. |
| **`run_seed_benchmarks()`** | Executes all deterministic gates with fixed RNG (`seed=42`) and logs immutable results to `benchmark_runs`. | Gives you a regression baseline before changing prompts, embeddings, or LoRA weights. |

## 4. Knowing When Guardrails Stop and Fine-Tuning Begins
Deterministic guardrails solve **structural safety and factual grounding** (catching syntax errors, blocking ungrounded guesses like `"Hulk economics"`). They do *not* teach subtle domain judgment—such as recognizing when a student's valid engineering elaboration (like referencing a `"CI phase"` during a quiz on `_clean_text`) deserves full credit. That boundary is where **Mutual Pedagogy (Chapter 4)**, **Data Attribution (Chapter 5)**, and **LoRA Weight Training (Chapter 6)** take over.

## 5. Chapter 3 Lab: Testing Refusal & Verification Gates
1. Launch `KERNEL >` and ask a deliberately ungrounded question:
   `Explain how Hulk economics changes with code refactoring`
   Verify that `ExplainerExpert` refuses to invent a definition for `"Hulk economics"` while grounding its refactoring analysis strictly in `docs/kernel_notes/sync_codebase.md`.
2. Run a quick Python check against `DeterministicVerifier`:
   ```bash
   PYTHONPATH=src python -c "
   from kernel.verifier import DeterministicVerifier
   v = DeterministicVerifier()
   print('Bad syntax:', v.verify_python_syntax('def broken(: pass'))
   print('Unsafe Cypher:', v.verify_opencypher_query('DROP GRAPH codebase_guru'))
   "
   ```
3. Run `sync` inside `KERNEL >` so Chapter 3 is indexed into `document_rag_graph` and bridged to `src/kernel/verifier.py`.
4. **Verify Recall & Check Cumulative Mastery:**
   Run `quiz Epistemic Humility & Deterministic Guardrails`, answer the grounded question, and then run `progress` to view your updated mastery scores across Chapters 0–3.
