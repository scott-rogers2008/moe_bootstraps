<!-- books/growing_an_ai_to_grow_with_your_business/ch01_opening_the_shop_doors.md -->
# Chapter 1: Opening the Shop Doors — Your First Conversation

## 1. Setting Up Your Private Workspace
Before your new AI apprentice can learn how your business runs, it needs a private workspace on your own computer—one where your files, notes, and conversations stay completely under your roof.

### Prerequisites (From `README.md`)
1. **Python 3.12+** with `uv`
2. **PostgreSQL 18+** with the `pgvector` extension enabled (`createdb moe_memory`)
3. **FalkorDB** running locally on `localhost:6379`
4. **Ollama** running locally with the four local models:
   ```bash
   ollama pull qwen2.5-coder:3b
   ollama pull qwen3.5:9b
   ollama pull nomic-embed-text
   ollama pull bge-m3
   ```

### Quickstart
From the repository root, create your virtual environment, verify the system health check, and launch the interactive console:
```bash
uv venv && source .venv/bin/activate
uv pip install -e .
PYTHONPATH=src python scripts/bootstrap_check.py
PYTHONPATH=src python -m kernel.experts.orchestrator
```
*(If you prefer a disposable sandbox that resets back to a clean slate in seconds, you can also run via `docker compose up -d`—see `docker-compose.yml` in the root directory. Perfect if you just want to learn and thus want to frequently go back to a clean slate.)*

## 2. Handing Your Apprentice AI (`sync`)
Adding some files to the AI so that it will know something about you.
* You can add a directory to books or docs, i.e. `mkdir docs/tests`
* You can start your tests with our example:  `cp example/business_example.md docs/tests`

When you launch the console, you will see your main prompt:

```text
🚀 Level 0 Kernel Orchestrator Live!
Commands: 'inspect' | 'sync' | 'quiz <topic>' | 'study <topic>' | 'progress' | or ask anything.

KERNEL >
```

Right now, your apprentice has just walked through the front door—it hasn't read any of your files yet. To introduce it to your workspace, type:

```text
sync
```

Behind the scenes, `sync` reads your handbooks (`books/`), guides and notes (`docs/`), outside reference briefs (`references/`), and project code (`src/`), organizes them into a searchable map, and links related concepts together. Whenever you add or edit a Markdown note later, running `sync` updates your apprentice's memory automatically.

## 3. Having Your First Real Conversation
You don't need stiff prompts or special syntax to work with your kernel. Talk to it like a colleague:

* **Ask a plain-English question:**
  ```text
  KERNEL > I'm not sure I understand how this system avoids making things up.
  ```
  Follow this one up by selecting 1. **Feynman Intuition & ELI5 Simplifier** (`feynman_simplifier`)

  or to ask about the document we added:
  ```text
  KERNEL > What is our wholesale delivery cutoff and Tier 2 pricing?
  ```
  Follow this up by selecting 1. **Data Attribution & Growth Meta-Learner** (`growth_expert`). It will give you a strange answer involving LiSSA (Linearized Stochastic Subspace Iteration) and how the AI grows which isn't what this question is about. So we'll now redirect it using:
  ```text
  KERNEL > route_feedback explainer_expert

  KERNEL > What is our wholesale delivery cutoff and Tier 2 pricing?
  ```
  Following up this time with 1. **Code-to-Docs Explainer Expert** (`explainer_expert`) and it will provide its thinking trace first, then with a final answer like:
    ```
    ### 🧠 [Code-to-Docs Explainer Expert] *(Level 0 | `qwen3.5:9b` | Gate: `0.557`)*

    Based on the verified documentation (`docs/tests/business_example.md`), here are the wholesale delivery cutoff and Tier 2 pricing details:

    ### Wholesale Delivery Cutoff
    *   **Deadline:** Orders must be placed by **2:00 PM Tuesday**.
    *   **Processing:** Orders meeting this deadline roast Wednesday morning for Thursday delivery.
    *   **Missed Deadline:** Orders placed after the cutoff roll to the following Tuesday unless an urgent rush fee ($25) is approved.

    ### Tier 2 Pricing & Requirements
    To qualify for Tier 2 pricing, accounts must order at least **15 lbs per delivery** (Tier 1 minimum) and meet the specific volume threshold of **50+ lbs/week**.

    *   **House Blends:** $10.25/lb (e.g., `Harbor Fog`, `Pier 4 Espresso`).
    *   **Single-Origin Roasts:** $12.00/lb.
    *   **Included Benefit:** Free weekly delivery.

    ---
    🛡️ **Citations**: `docs/tests/business_example.md, docs/kernel_notes/growth_expert__compute_attribution.md`

    ```
* **Notice how the front desk clarifies instead of guessing:**
  When a question could go in more than one helpful direction—such as a plain-English analogy versus a technical walkthrough—the front desk pauses and asks which specialist you want right now with (Reply with `1`, `2`, `3`, or `4`). Once you pick, **it remembers your preference** so similar questions are more likely to route there automatically next time.
* **Shift gears whenever you want:**
  * Want a jargon-free analogy? Ask naturally or type `simplify <topic>`.
  * Want outside background research saved to your `references/` folder? Type `research <topic>`.
  * Want a friendly overview of where to start learning? Type `study` or `progress`.

## 4. Chapter 1 Hands-On Walkthrough (5 Minutes)
Try these four steps in your `KERNEL >` console to experience your local apprentice firsthand:

1. **Load your workspace:** Run `sync` and wait for the confirmation summary.
2. **Start a conversation:** Ask `What makes a local AI apprentice more trustworthy than a cloud chatbot?` and check the `Citations` line at the bottom showing exactly where the answer came from.
    * If you pick a route that gives a strange answer you can reroute to a different expert ie:
    ```
    route_feedback feynman_simplifier
    ```
    or
    ```
    route_feedback explainer_expert
    ```
    (other routes will be explained in more detail as we go along)
3. **Ask a follow-up naturally:** Without repeating the topic, ask `How does that work in practice?`—your apprentice remembers the active conversation and stays right on thread.
    * needing to select a route will also decrease the more this AI gets to know you.
4. **Check your shop dashboard:** Run `inspect` to see your active specialists, loaded documents, and system health at a glance.
