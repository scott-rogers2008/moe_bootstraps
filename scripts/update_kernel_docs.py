# scripts/update_kernel_docs.py
"""
Batch Self-Documentation Updater:
Syncs `src/kernel` ASTs, finds public methods without a note in `docs/kernel_notes/`,
and invokes `ExplainerExpert.document_and_link_method()` to author & bridge them.

Usage:
    PYTHONPATH=src python scripts/update_kernel_docs.py
    PYTHONPATH=src python scripts/update_kernel_docs.py --force
"""

import os
import sys
from kernel.config import REPO_ROOT
from kernel.experts.orchestrator import KernelOrchestrator


def main():
    force = "--force" in sys.argv
    orch = KernelOrchestrator()

    print("🔄 Syncing codebase AST and existing Markdown trees...")
    code_stats = orch.experts["code_expert"].sync_codebase("src/kernel")
    doc_stats = orch.doc_loader.sync_markdown_trees()
    print(f"   Code: {code_stats} | Docs: {doc_stats}\n")

    # Query all non-private methods indexed in FalkorDB codebase_guru
    res = orch.gs.code_graph.query("""
        MATCH (f:File)-[:CONTAINS]->(m:Method)
        WHERE NOT m.name STARTS WITH '_'
        RETURN DISTINCT m.name, f.path
        ORDER BY f.path ASC, m.name ASC
    """)

    notes_dir = os.path.join(REPO_ROOT, "docs", "kernel_notes")
    os.makedirs(notes_dir, exist_ok=True)

    targets = []
    seen_pairs = set()
    for m_name, f_path in res.result_set:
        clean_name = str(m_name).strip('"')
        clean_file = str(f_path).strip('"')
        pair = (clean_file, clean_name)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        mod_stem = os.path.splitext(os.path.basename(clean_file))[0]
        note_path = os.path.join(notes_dir, f"{mod_stem}__{clean_name}.md")
        if force or not os.path.exists(note_path):
            targets.append((clean_name, clean_file))

    if not targets:
        print("✅ All public kernel methods already have notes in `docs/kernel_notes/`.")
        return

    print(f"📘 Generating design notes for {len(targets)} method(s)...\n")
    for idx, (m_name, f_path) in enumerate(targets, start=1):
        print(f"[{idx}/{len(targets)}] Documenting `{m_name}` ({f_path})...")
        out = orch.experts["explainer_expert"].document_and_link_method(m_name, file_path=f_path)
        print(f"   -> {out.get('status')} | {out.get('doc_path')}\n")

    print("🎉 Self-documentation update complete!")


if __name__ == "__main__":
    main()
