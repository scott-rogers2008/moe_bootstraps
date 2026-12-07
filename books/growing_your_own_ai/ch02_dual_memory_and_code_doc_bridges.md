<!-- books/growing_your_own_ai/ch02_dual_memory_and_code_doc_bridges.md -->
# Chapter 2: Dual-Store Memory & The Code ↔ Doc Bridge

## 1. Why One Database Is Not Enough
A growing AI system handles two fundamentally different shapes of memory:
* **Tabular, Transactional & Vector State (`PostgresKernelStore`):** Expert definitions, routing centroids (`vector(1024)`), training samples, attribution scores, and benchmark logs belong in **PostgreSQL 18 + `pgvector`** (`src/kernel/memory/postgres_store.py`), where foreign keys, `ON CONFLICT` upserts, and exact cosine distance operators (`<=>`) enforce relational integrity.
* **Structural & Multi-Hop Topology (`GraphKernelStore`):** Code containment (`File -[:CONTAINS]-> Method -[:HAS_CHUNK]-> Chunk`), document provenance (`Chunk -[:FROM_DOCUMENT]-> Document`), cross-graph bridges (`Method -[:DOCUMENTED_BY]-> DocReference`), and learning trajectories (`Goal -[:RECORDED_PERFORMANCE]-> PerformanceRecord`) belong in **FalkorDB** (`src/kernel/memory/graph_store.py`).

## 2. How `KernelDocLoader` Chunks by Meaning, Not Arbitrary Line Counts
Naive text splitters chop documents every 500 characters, often severing an equation or argument mid-thought. `KernelDocLoader.semantic_chunk()` (`src/kernel/memory/doc_loader.py`) preserves conceptual boundaries:
1. Splits raw Markdown on paragraph breaks (`\n\n`) and sanitizes image embeds and table dividers (`_clean_text()`).
2. Embeds every paragraph using `bge-m3` (`1024` dimensions).
3. Computes cosine similarity between adjacent paragraphs and sets a dynamic split threshold at $\mu - \text{sensitivity} \cdot \sigma$.
4. Accumulates paragraphs until either `max_chars` (2000) is reached or semantic similarity drops below the threshold (once `min_chars` of 400 is met).

## 3. Bridging Code and Prose (`link_code_and_docs`)
Once `CodeExpert.sync_codebase()` indexes your Python ASTs into `codebase_guru` and `KernelDocLoader.sync_markdown_trees()` indexes your Markdown files into `document_rag_graph`, `GraphKernelStore.link_code_and_docs()` scans document chunks for exact file paths and word-boundary symbol names (`\bmethod_name\b`) and creates deterministic `(:DocReference)` bridges.

When you ask `ExplainerExpert` how a function works, `fetch_method_with_docs()` retrieves both the AST implementation and every linked Markdown design note as a single grounded unit—and when you ask about a term not present in your stores (such as `"Hulk economics"`), the expert explicitly refuses to guess.

## 4. Chapter 2 Lab: Ingesting an External Reference Document
Rather than bloating `src/kernel/` with site-specific web scrapers, inspect **`scripts/example_fetch_reference.py`**—a heavily commented, zero-dependency script built entirely with Python's standard library (`urllib.request`, `html.parser`, `re`):

1. **Inspect `scripts/example_fetch_reference.py`:**
   Read through `CleanHTMLTextExtractor` and `fetch_and_clean_reference()` to see how stripping navigation tags and inline print page markers (`p205`) prevents structural noise from skewing your `bge-m3` embeddings.
2. **Fetch the Example Reference into `references/`:**
   ```bash
   PYTHONPATH=src python scripts/example_fetch_reference.py
   ```
   This downloads Plutarch's [*On Listening to Lectures* (*De auditu*)](https://uchicago.edu) and saves clean Markdown to `references/plutarch_de_auditu.md`. *(Optional: copy the script to fetch a second primary source of your own choice!)*
3. **Sync into FalkorDB:**
   Launch `KERNEL >` and run `sync`. Watch `KernelDocLoader` detect the new file via SHA-256 hash diff, split it into semantic chunks with `bge-m3`, and store it in `document_rag_graph`.
4. **Test Grounded Synthesis & Closing Quiz:**
   * Ask: `Explain Plutarch's metaphor of kindling wood versus filling a bottle and how it applies to our kernel` and verify the `Citations` footer cites `references/plutarch_de_auditu.md`.
   * Run `quiz Dual-Store Memory & The Code-Doc Bridge`, answer the question, and run `progress` to view your updated mastery matrix.
