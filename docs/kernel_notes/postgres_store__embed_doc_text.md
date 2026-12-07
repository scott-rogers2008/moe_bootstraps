# `embed_doc_text` (`src/kernel/memory/postgres_store.py`)

# Design Note: `embed_doc_text` (`src/kernel/memory/postgres_store.py`)

## 1. Purpose & First Principles
This function serves as the **deterministic bridge** between unstructured text and the vector index within our RAG architecture. 

*   **Architectural Role**: It abstracts the complexity of the Ollama inference client, ensuring that all document ingestion paths rely on a single, consistent source for semantic representation.
*   **First Principles**: 
    *   **Uniformity**: Regardless of whether input is a single string or a batch list, the output contract remains a `list` (where a single item implies a list containing one vector). This simplifies downstream batching logic in the retrieval layer.
    *   **Dimensional Integrity**: It enforces a strict 1024D dimensionality constraint (`bge-m3`), preventing schema drift in the PostgreSQL vector column.

## 2. Data & State Flow
*   **Input Contract**: Accepts `str | list[str]`.
    *   If `str`: Internally normalized to `[text_input]` for batch processing efficiency.
    *   If `list[str]`: Passed directly to the inference engine.
*   **Execution Path**: 
    1.  Normalizes input into a list.
    2.  Invokes `OLLAMA_CLIENT.embed` with model `DOC_EMBED_MODEL`.
    3.  Extracts the `embeddings` payload from the response dictionary.
*   **Return Contract**: Returns `list[float]`.
    *   **Single Input Case**: Returns a flat list of 1024 floats (the vector itself).
    *   **Batch Input Case**: Returns a list of lists (one vector per input string).

## 3. Failure Modes & Invariants
*   **Empty Response Handling**: If the Ollama client returns an empty `embeddings` list (e.g., due to model unavailability or timeout), the function defaults to `[0.0] * 1024`. 
    *   *Risk*: Injecting zero-vectors into the index may degrade retrieval quality but prevents system crashes; downstream logic must treat these as "unknown" or filter them out before indexing.
*   **Dimensional Mismatch**: The function assumes `bge-m3` output is exactly 1024D. If the model version changes or configuration drifts, the returned vector length will violate the database schema constraints.
*   **Batch vs. Single Ambiguity**: The return type differs based on input shape (Flat list vs. List of lists). Consumers must strictly check `isinstance(text_input, str)` before calling this function to avoid unpacking errors.
