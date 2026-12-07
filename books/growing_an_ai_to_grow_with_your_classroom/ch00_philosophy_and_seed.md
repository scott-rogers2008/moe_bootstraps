<!-- books/growing_an_ai_to_grow_with_your_classroom/ch00_philosophy_and_seed.md -->
# Chapter 0: Kindling, Not Filling — Building a Classroom AI You Own

## 1. The Educator's Dilemma: Shortcut Machines vs. Real Learning
Every teacher faces a growing tension with modern AI tools:
* **Generic cloud chatbots are built to hand over finished answers.** When a student pastes a prompt and gets a polished paragraph back in two seconds, learning stops—and when a teacher asks a cloud model to draft lesson materials, it rarely admits when it is guessing or blending outside assumptions into your curriculum.
* **Student privacy and institutional memory matter.** Sending student work, IEP accommodations, or local curriculum guides to third-party servers raises real privacy concerns—and every new chat session starts from scratch without remembering your syllabus, pacing, or teaching style.

What if you treated AI less like an answer vending machine and more like **a local teaching assistant you mentor on Day 1**—one that runs privately on your own computer, grounds every answer in your verified course materials, admits when a topic isn't in your syllabus yet, and grows alongside both you and your students?

## 2. Kindling, Not Filling
Two thousand years ago, the philosopher Plutarch wrote in [*On Listening to Lectures* (*De auditu*, §18)](https://uchicago.edu):

> *"For the mind does not require filling like a bottle, but rather, like wood, it only requires kindling to create in it an impulse to think independently and an ardent desire for the truth."*

That principle sits at the center of this handbook and this AI system. An AI that simply hands out answers while learners passively copy them leaves both the student and the system unchanged. True growth happens in **both directions**:
* **You guide the system** by loading your syllabi, rubrics, and reading guides, steering which specialist handles a question, and curating examples of clear explanations and fair grading.
* **The system supports you and your learners** by breaking tough concepts into plain-English analogies first, gathering corroborated outside references when you build a new unit, and tracking mastery transparently without forcing premature exams.

## 3. Four Promises Your Local AI Makes on Day 1
Even if you don't have a background in programming or AI, this system will help you learn and adapt to how you want to grow your classroom together. Before you add a single line of code or train any custom models, your starting system (the **Level 0 Kernel**) enforces four simple rules designed for educational trust:

| Trust Promise | What It Means in Plain English | How the System Enforces It |
| :--- | :--- | :--- |
| **1. Your Classroom Stays Yours** | Every model, database, and lesson file lives locally on your machine. Nothing is rented or uploaded to external clouds. | Runs local models via Ollama alongside local PostgreSQL and FalkorDB memory stores. |
| **2. Zero Bluffing** | If your course files don't cover a question, the AI says *"I don't have that in our records"* instead of inventing an explanation. | Every factual answer must attach verified citations from your local files or corroborated external research. |
| **3. Specialists Over Generalists** | Instead of one overworked model doing everything poorly, requests route to focused roles (Researcher, Simplifier, Explainer, Learning Coach, Quiz Assessor). | A smart front-desk router learns which specialist you prefer and asks a quick clarifying question whenever a request is ambiguous. |
| **4. Auditable Growth** | You can inspect what the AI knows, see which training examples helped or hurt, and track real mastery over time. | Built-in `inspect` and `progress` dashboards measure both concept mastery and each AI specialist's reliability. |

## 4. What You Will Build in This Handbook
You do not need a computer science degree to follow this guide. Starting with a working, ready-to-run seed repository, you will:
1. **Boot your local teaching workspace** and have your first lesson-prep conversation (**Chapter 1**).
2. **Test its honesty and academic integrity**—watching it refuse to guess, pull corroborated outside sources, and help you co-write clear guides without inventing facts (**Chapter 2**).
3. **Work with your specialist crew** to climb a gradual incline from everyday analogies to grounded recall checks (**Chapter 3**).
4. **Build lasting curriculum memory** across units and semesters while continuously refining how your AI team supports your classroom (**Chapters 4–6**).

Let's open the classroom doors and get your system running in **Chapter 1**.
