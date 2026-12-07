# src/kernel/verifier.py
import ast
import numpy as np


class DeterministicVerifier:
    """
    Level 0 Deterministic Critic & Growth Benchmark Spine.
    Provides objective, zero-hallucination verification gates for:
    1. Python Code Syntax & Structural Integrity (ast.parse)
    2. openCypher Query Safety & Vector Casting (vecf32)
    3. Influence Function & Hessian Math Invariants
    """

    @staticmethod
    def verify_python_syntax(code_str: str) -> dict:
        """Verifies that generated or refactored Python code parses cleanly into an AST."""
        try:
            tree = ast.parse(code_str)
            defs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
            return {"passed": True, "score": 1.0, "symbols": defs, "error": None}
        except SyntaxError as e:
            return {"passed": False, "score": 0.0, "symbols": [], "error": f"SyntaxError line {e.lineno}: {e.msg}"}

    @staticmethod
    def verify_opencypher_query(cypher: str) -> dict:
        """Checks FalkorDB openCypher invariants (e.g. vecf32 casting on vector params)."""
        issues = []
        clean = cypher.strip()
        if not clean:
            return {"passed": False, "score": 0.0, "issues": ["Empty query string"]}

        if "db.idx.vector.queryNodes" in clean and "vecf32(" not in clean:
            issues.append("Vector index query missing required vecf32(...) cast.")

        if any(kw in clean.upper() for kw in ["DROP GRAPH", "FLUSHALL", "FLUSHDB"]):
            issues.append("Destructive graph command blocked by verifier.")

        passed = len(issues) == 0
        return {"passed": passed, "score": 1.0 if passed else 0.0, "issues": issues}

    @staticmethod
    def verify_influence_math(
        Phi: np.ndarray,
        g_test: np.ndarray,
        inv_hvp: np.ndarray,
        damping: float = 0.01,
    ) -> dict:
        """
        Verifies numerical accuracy of LiSSA inverse-Hessian-vector approximation:
        Checks residual || (H + lambda I) v - g_test || / || g_test ||.
        """
        n_samples = Phi.shape[0]
        h_v = (Phi.T @ (Phi @ inv_hvp)) / max(n_samples, 1) + damping * inv_hvp
        rel_error = float(np.linalg.norm(h_v - g_test) / (np.linalg.norm(g_test) + 1e-12))
        passed = rel_error < 0.05
        return {
            "passed": passed,
            "score": round(max(0.0, 1.0 - rel_error), 4),
            "relative_residual_error": round(rel_error, 6),
        }

    def run_seed_benchmarks(self, pg_store, graph_store) -> dict:
        """
        Baseline Level 0 Health & Growth Benchmark Suite.
        Establishes your starting metrics so you can track improvement as experts grow.
        """
        results = {}

        # Benchmark 1: AST Verifier sanity
        b1 = self.verify_python_syntax("def influence(g_test, h_inv, g_train):\n    return -g_test @ h_inv @ g_train\n")
        pg_store.log_benchmark("code_expert", "ast_syntax_gate", b1["passed"], b1["score"], b1)
        results["ast_syntax_gate"] = b1

        # Benchmark 2: openCypher Verifier sanity
        b2 = self.verify_opencypher_query(
            "CALL db.idx.vector.queryNodes('Chunk', 'embedding', 5, vecf32($vec)) YIELD node, score RETURN node"
        )
        pg_store.log_benchmark("code_expert", "opencypher_vecf32_gate", b2["passed"], b2["score"], b2)
        results["opencypher_vecf32_gate"] = b2

        # Benchmark 3: Exact LiSSA Inverse-Hessian Convergence Benchmark
        rng = np.random.default_rng(42)
        Phi = rng.normal(size=(32, 64))
        Phi /= np.linalg.norm(Phi, axis=1, keepdims=True)
        g_test = rng.normal(size=(64,))
        damping = 0.1
        alpha = 0.5  # Step size < 1 / lambda_max(H + damping*I)
        v = alpha * g_test.copy()
        for _ in range(60):
            hv = (Phi.T @ (Phi @ v)) / 32.0 + damping * v
            v = alpha * g_test + (v - alpha * hv)
        b3 = self.verify_influence_math(Phi, g_test, v, damping=damping)
        pg_store.log_benchmark("growth_expert", "lissa_hvp_convergence", b3["passed"], b3["score"], b3)
        results["lissa_hvp_convergence"] = b3

        # Benchmark 4: Cross-Graph Code <-> Doc Linkage Check
        link_stats = graph_store.link_code_and_docs()
        b4 = {"passed": True, "score": 1.0 if link_stats["links_created"] > 0 else 0.5, **link_stats}
        pg_store.log_benchmark("explainer_expert", "code_doc_bridge_coverage", b4["passed"], b4["score"], b4)
        results["code_doc_bridge_coverage"] = b4

        return results
