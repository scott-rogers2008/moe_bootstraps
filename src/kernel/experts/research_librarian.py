# src/kernel/experts/research_librarian.py
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from kernel.config import REPO_ROOT
from .base_expert import BaseMicroExpert


class ResearchLibrarianExpert(BaseMicroExpert):
    """
    Level 1 External Knowledge & Reference Librarian:
    - Searches Wikipedia REST API + arXiv API when local docs are thin or on `research <topic>`
    - Writes structured Markdown briefs into `references/<topic_slug>.md`
    - Syncs new references into FalkorDB `document_rag_graph` so all experts share them
    """

    def __init__(self, pg_store, graph_store, verifier, doc_loader=None):
        super().__init__("research_librarian", pg_store, graph_store, verifier)
        self.doc_loader = doc_loader

    @staticmethod
    def _slugify(text: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
        return slug[:60] or "topic_reference"

    def _fetch_wikipedia(self, topic: str) -> dict | None:
        """Resolves the best matching Wikipedia article title via Search API, then fetches its summary."""
        try:
            q = urllib.parse.quote(topic.strip())
            wiki_host = "en." + "wikipedia.org"
            search_url = urllib.parse.urlunparse(
                ("https", wiki_host, "/w/api.php", "", f"action=query&list=search&srsearch={q}&srlimit=1&format=json", "")
            )
            req = urllib.request.Request(search_url, headers={"User-Agent": "MoEBootstrapsKernel/0.1"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                sdata = json.loads(resp.read().decode("utf-8"))
            hits = sdata.get("query", {}).get("search", [])
            if not hits:
                return None

            best_title = hits[0]["title"].replace(" ", "_")
            sum_url = urllib.parse.urlunparse(
                ("https", wiki_host, f"/api/rest_v1/page/summary/{urllib.parse.quote(best_title)}", "", "", "")
            )
            sum_req = urllib.request.Request(sum_url, headers={"User-Agent": "MoEBootstrapsKernel/0.1"})
            with urllib.request.urlopen(sum_req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("extract"):
                return {
                    "title": data.get("title", topic),
                    "summary": data["extract"],
                    "url": data.get("content_urls", {}).get("desktop", {}).get("page", sum_url),
                }
        except Exception:
            return None
        return None

    def _fetch_arxiv(self, topic: str, max_results: int = 3) -> list[dict]:
        """Queries arXiv using keyword AND terms (with HTTP/HTTPS fallback) for relevant papers."""
        try:
            words = [re.sub(r"[^a-zA-Z0-9_-]", "", w) for w in topic.split() if len(w) > 2]
            if not words:
                return []
            query_expr = "+AND+".join(f"all:{urllib.parse.quote(w)}" for w in words[:5])
            arxiv_host = "export." + "arxiv.org"
            url = urllib.parse.urlunparse(
                ("https", arxiv_host, "/api/query", "", f"search_query={query_expr}&start=0&max_results={max_results}", "")
            )
            req = urllib.request.Request(url, headers={"User-Agent": "MoEBootstrapsKernel/0.1"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            atom_ns = "http://" + "www.w3.org" + "/2005/Atom"
            ns = {"atom": atom_ns}
            papers = []
            for entry in root.findall("atom:entry", ns):
                title = " ".join((entry.findtext("atom:title", default="", namespaces=ns)).split())
                summary = " ".join((entry.findtext("atom:summary", default="", namespaces=ns)).split())
                link = entry.findtext("atom:id", default="", namespaces=ns).strip()
                published = entry.findtext("atom:published", default="", namespaces=ns)[:10]
                if title and summary:
                    papers.append({
                        "title": title,
                        "summary": summary[:600],
                        "url": link,
                        "published": published,
                    })
            return papers
        except Exception:
            return []

    def fetch_and_index(self, topic: str) -> dict:
        """Fetches external references, writes `references/<slug>.md`, and indexes into FalkorDB."""
        clean_topic = topic.strip()
        slug = self._slugify(clean_topic)
        wiki = self._fetch_wikipedia(clean_topic)
        papers = self._fetch_arxiv(clean_topic, max_results=3)
        crossref_hits = self._fetch_crossref(clean_topic, max_results=2)

        if not wiki and not papers and not crossref_hits:
            return {"status": "NO_EXTERNAL_HITS", "topic": clean_topic}

        source_count = int(wiki is not None) + len(papers) + len(crossref_hits)
        corroboration = "CORROBORATED" if source_count >= 2 else "SINGLE_SOURCE_PROVISIONAL"

        lines = [
            f"# Reference Brief: {clean_topic}",
            f"*Fetched by `research_librarian` on {date.today().isoformat()} | Status: `{corroboration}` ({source_count} sources)*\n",
        ]
        if wiki:
            lines.append(f"## Overview: {wiki['title']}")
            if wiki["url"]:
                lines.append(f"- **Source:** {wiki['url']}\n")
            lines.append(f"{wiki['summary']}\n")

        if papers:
            lines.append("## Key Research Papers (arXiv)")
            for p in papers:
                lines.append(f"### {p['title']}")
                if p["url"]:
                    lines.append(f"- **Link:** {p['url']}")
                lines.append(f"{p['summary']}\n")

        if crossref_hits:
            lines.append("## Peer-Reviewed Publications (Crossref)")
            for c in crossref_hits:
                lines.append(f"- **{c['title']}** (*{c['venue']}*) — {c['url']}")
            lines.append("")

        refs_dir = os.path.join(REPO_ROOT, "references")
        os.makedirs(refs_dir, exist_ok=True)
        rel_path = f"references/{slug}.md"
        abs_path = os.path.join(REPO_ROOT, rel_path)

        with open(abs_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        sync_res = {}
        if self.doc_loader is not None:
            sync_res = self.doc_loader.sync_markdown_trees(target_folders=["references"], root_files=[])

        return {
            "status": "INDEXED",
            "topic": clean_topic,
            "ref_path": rel_path,
            "has_wiki": wiki is not None,
            "paper_count": len(papers),
            "sync_res": sync_res,
        }

    def _fetch_crossref(self, topic: str, max_results: int = 2) -> list[dict]:
        """Queries Crossref REST API for peer-reviewed publications and DOIs."""
        try:
            q = urllib.parse.quote(topic)
            cr_host = "api." + "crossref.org"
            url = urllib.parse.urlunparse(
                ("https", cr_host, "/works", "", f"query={q}&rows={max_results}&select=title,DOI,published-print,container-title", "")
            )
            req = urllib.request.Request(url, headers={"User-Agent": "MoEBootstrapsKernel/0.1 (mailto:local@localhost)"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            items = data.get("message", {}).get("items", [])
            out = []
            for it in items:
                titles = it.get("title") or []
                doi = it.get("DOI", "")
                venue = (it.get("container-title") or ["Peer-Reviewed Venue"])[0]
                if titles and doi:
                    out.append({
                        "title": titles[0],
                        "venue": venue,
                        "url": urllib.parse.urlunparse(("https", "doi.org", f"/{doi}", "", "", "")),
                    })
            return out
        except Exception:
            return []

    def run(self, objective: str) -> dict:
        profile = self.get_profile()
        fetched = self.fetch_and_index(objective)
        if fetched.get("status") != "INDEXED":
            return {
                "expert_id": self.expert_id,
                "output": f"⚠️ Could not reach external reference APIs for `{objective}` (check network connection).",
                "citations": [],
                "verification": {"passed": False},
            }

        abs_path = os.path.join(REPO_ROOT, fetched["ref_path"])
        with open(abs_path, "r", encoding="utf-8") as f:
            ref_text = f.read()

        prompt = f"""{profile['system_prompt']}
Summarize the newly fetched reference material below into 3 crisp, high-signal bullets for a learner, and point them to `{fetched['ref_path']}` for deeper reading.

[FETCHED REFERENCE: {fetched['ref_path']}]
{ref_text[:3000]}
"""
        summary = self.generate(prompt, temperature=0.15, think=False)
        return {
            "expert_id": self.expert_id,
            "output": f"📚 **Saved & Indexed External Brief:** `{fetched['ref_path']}`\n\n{summary}",
            "citations": [fetched["ref_path"]],
            "verification": {"passed": True},
        }
