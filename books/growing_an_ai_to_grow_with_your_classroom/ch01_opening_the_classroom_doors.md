<!-- books/growing_an_ai_to_grow_with_your_classroom/ch01_opening_the_classroom_doors.md -->
# Chapter 1: Opening the Classroom Doors — Your First Lesson-Prep Conversation

## 1. Setting Up Your Private Classroom Workspace
Before your new AI teaching assistant can help you plan units or support student learning, it needs a private workspace on your own computer—one where your lesson plans, rubrics, and conversations stay completely under your control.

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
*(If you prefer a disposable sandbox that resets back to a clean slate in seconds, you can also run via `docker compose up -d`—see `docker-compose.yml` in the root directory. Ideal if you want to experiment freely and reset to a fresh classroom anytime.)*

## 2. Handing Your Assistant the Curriculum Binder (`sync`)
Add a test folder and copy our sample lesson plan into it so your assistant has real classroom material to work with:
* Create a test folder inside `docs/`: `mkdir -p docs/tests`
* Copy the sample unit plan: `cp example/lesson_plan_example.md docs/tests/`

When you launch the console, you will see your main prompt:

```text
🚀 Level 0 Kernel Orchestrator Live!
Commands: 'inspect' | 'sync' | 'quiz <topic>' | 'study <topic>' | 'progress' | or ask anything.

KERNEL >
```

Right now, your assistant has just walked into the classroom—it hasn't read your files yet. To index your workspace, type:

```text
sync
```

Behind the scenes, `sync` reads your handbooks (`books/`), lesson plans and guides (`docs/`), outside reference briefs (`references/`), and project files (`src/`), organizes them into a searchable map, and links related concepts together. Whenever you add or edit a Markdown note later, running `sync` updates your assistant's memory automatically.

## 3. Having Your First Lesson-Prep Conversation
You don't need stiff prompts or special syntax to work with your kernel. Talk to it like a co-teacher:

* **Ask a plain-English question:**
  ```text
  KERNEL > I'm not sure I understand how this system avoids making things up.
  ```
  If the front desk pauses to ask which specialist should answer, select **Feynman Intuition & ELI5 Simplifier** (`feynman_simplifier`) for a clear everyday analogy.

* **Ask about the lesson plan we added:**
  ```text
  KERNEL > What are Wednesday's lab safety rules and the lab report grading breakdown?
  ```
  If the front desk routes to the wrong specialist (or offers a menu where another role is selected first), redirect it cleanly with:
  ```text
  KERNEL > route_feedback explainer_expert

  KERNEL > What are Wednesday's lab safety rules and the lab report grading breakdown?
  ```
  When **Code-to-Docs Explainer Expert** (`explainer_expert`) answers, it grounds every detail—signed lab safety contract, closed-toe shoes and splash goggles, `40% / 40% / 20%` rubric weights, and Friday 3:00 PM due date—directly in `docs/tests/lesson_plan_example.md`.

* **Notice how the front desk clarifies instead of guessing:**
  When a question could go in more than one helpful direction—such as an everyday analogy for students versus a strict check of your syllabus—the front desk pauses and asks which specialist you want right now (`Reply with 1, 2, 3, or 4`). Once you pick, **it remembers your preference** so similar questions are more likely to route there automatically next time.

* **Shift gears whenever you want:**
  * Want a student-friendly analogy? Ask naturally or type `simplify <topic>`.
  * Want outside background research saved to your `references/` folder? Type `research <topic>`.
  * Want a friendly overview of where to start learning? Type `study` or `progress`.

## 4. Chapter 1 Hands-On Walkthrough (5 Minutes)
Try these four steps in your `KERNEL >` console to experience your local teaching assistant firsthand:

1. **Load your curriculum:** Copy `example/lesson_plan_example.md` into `docs/tests/` and run `sync`.
2. **Start a conversation:** Ask `What are Wednesday's lab safety rules and the lab report grading breakdown?` and check the `Citations` line at the bottom showing `docs/tests/lesson_plan_example.md`.
   * If a route ever gives an unexpected answer, steer it with:
     ```text
     route_feedback explainer_expert
     ```
     or
     ```text
     route_feedback feynman_simplifier
     ```
3. **Ask a follow-up naturally:** Without repeating the unit name, ask `What accommodations are listed for Thursday's check?`—your assistant remembers the active conversation and stays right on thread. *(Needing to select a route will also decrease the more the AI gets to know you.)*
4. **Check your classroom dashboard:** Run `inspect` to see your active specialists, loaded documents, and system health at a glance.
