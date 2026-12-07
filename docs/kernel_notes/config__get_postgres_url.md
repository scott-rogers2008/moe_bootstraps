# `get_postgres_url` (`src/kernel/config.py`)

# Design Note: `get_postgres_url` (`src/kernel/config.py`)

## 1. Purpose & First Principles
This function serves as the **single source of truth** for constructing the database connection string required by the kernel's persistence layer. 

In a distributed system, hardcoding credentials or relying on environment-specific string formatting leads to brittle deployments and security risks (e.g., exposing passwords in logs). By centralizing URL construction here, we enforce:
*   **Security Hygiene**: Credentials are injected programmatically only when necessary, avoiding plaintext exposure in static config files.
*   **Protocol Consistency**: Ensures the `postgresql+psycopg` dialect is uniformly applied across all kernel components.
*   **Decoupling**: The kernel logic remains agnostic to connection details; it simply consumes the resulting string.

## 2. Data & State Flow
*   **Inputs**: Relies on module-level constants (`PSQL_USER`, `PSQL_PASSWORD`, `PSQL_HOST`, `PSQL_PORT`, `PSQL_DB`) defined elsewhere in the configuration context.
*   **Logic Flow**:
    1.  Evaluates the presence of `PSQL_PASSWORD`.
    2.  Constructs the authentication segment (`user:pass@` or `user@`).
    3.  Interpolates host, port, and database name into the standard URI format.
*   **Return Contract**: Returns a single `str` conforming to the `postgresql+psycopg://` dialect, ready for immediate injection into `psycopg2.connect()` or similar drivers.

## 3. Failure Modes & Invariants
*   **Missing Password Handling**: The function explicitly handles the case where `PSQL_PASSWORD` is falsy (empty string or `None`). It defaults to a user-only auth scheme (`user@`). 
    *   *Invariant*: If the database server requires authentication but no password is provided, the connection will fail at runtime. This function does not validate server requirements; it assumes the provided credentials match the target server's policy.
*   **Empty Host/DB**: No validation is performed on `PSQL_HOST`, `PSQL_PORT`, or `PSQL_DB`. If these are empty strings, the resulting URL will be malformed (e.g., `postgresql+psycopg://user@:/`).
    *   *Mitigation*: Validation should occur upstream in the configuration loading phase.
*   **Special Characters**: The function performs naive string interpolation. If credentials contain special characters (e.g., `%`, `/`, `:`), they must be URL-encoded by the caller or stored as encoded values, otherwise the connection will fail due to URI parsing errors.
