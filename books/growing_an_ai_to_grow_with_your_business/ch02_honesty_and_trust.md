<!-- books/growing_an_ai_to_grow_with_your_business/ch02_honesty_and_trust.md -->
# Chapter 2: "I Don't Know" Is a Feature — Building Real Trust

## 1. Why Fluent Guessing Is a Liability in Business
Most AI tools are trained to be agreeable. If a customer asks whether your company offers overnight international shipping—and your policies say nothing about it—a standard chatbot will often invent a polite, plausible-sounding answer rather than admit a gap. In a real business, a confident guess about pricing, return rules, or legal terms costs money and credibility.

Your local apprentice is built around the opposite rule: **an honest "I don't have that in our records" is far more valuable than a smooth guess.**

## 2. Three Layers of Honesty in Your Kernel
To keep your apprentice grounded as your business grows, the system separates **verified company records**, **outside research**, and **casual conversation** into strict lanes:

| Information Lane | Where It Lives | How Your Apprentice Treats It |
| :--- | :--- | :--- |
| **1. Company Playbooks & Guides** | `docs/` and `books/` (indexed via `sync`) | **Primary Ground Truth.** Every factual answer must cite the exact file where the policy or procedure appears. |
| **2. Corroborated Outside Research** | `references/` (saved via `research <topic>`) | **Verified External Knowledge.** Pulled from independent sources (Wikipedia, arXiv, Crossref) with clickable source links before indexing. |
| **3. Casual Chat & Intuitions** | Short-term `session_history` & `conversation_episodes` | **Helpful Context, Never Official Policy.** Remembers what you talked about earlier without ever overwriting your company records or poisoning model training. |

## 3. Seeing Refusal and Verification in Action
When you ask a question that isn't covered in your `books/`, `docs/` or `references/` folders:
1. **Strict Grounding (`ExplainerExpert` & `CodeExpert`):** If your local knowledge graph has no matching documents—or if you ask about a product, fee, or policy not written in your files—the specialist refuses to invent details and tells you what is missing.
2. **Transparent Intuition (`FeynmanSimplifierExpert`):** When you ask for a plain-English analogy of a general concept (like *Bayesian Knowledge Tracing* or *supply-chain safety stock*) that isn't in your local folder yet, the simplifier uses its general training to build an everyday mental model—and explicitly labels the citation `parametric:qwen3.5:9b` so you always know it came from general knowledge rather than your company binder.
3. **Never Auto-Saving Unverified Chat:** Even when an analogy is great, the kernel **never** automatically writes its own unverified replies into `docs/` or your training set. New facts only become permanent memory when *you* add a file to `books/`, `docs/`, or `references/` and then run (`sync`) or run (`research <topic>`).
4. **Help in Documenting:** While it won't write the documents for you, because of the possibilities of inventing falsehoods, it will help you write your documents and work with you to make sure that they are clear and easy to understand.

## 4. Chapter 2 Hands-On Walkthrough: Testing Boundaries & Adding Research
Launch `KERNEL >` (`PYTHONPATH=src python -m kernel.experts.orchestrator`) and put your apprentice's honesty to the test using the Harborview Roasters playbook (`docs/tests/business_example.md`) from Chapter 1:

1. **Test a Missing Policy (Refusal Gate):**
   Ask about something that does **not** exist in `business_example.md`:
   ```text
   KERNEL > Do we offer overnight international air shipping or frozen green-bean storage?
   ```
   *(If the front desk asks who should handle it, pick `Code-to-Docs Explainer Expert`, or run `route_feedback explainer_expert` afterward.)* Notice that instead of inventing shipping rates, it sticks strictly to what is written in `docs/tests/business_example.md`.
2. **Pull Real Outside Research (`research`):**
   Suppose you want background knowledge on wholesale inventory forecasting saved into your permanent reference library:
   ```text
   KERNEL > research safety stock inventory management
   ```
   Watch `Research & Reference Librarian` fetch external summaries and papers, save a clean Markdown brief to `references/safety_stock_inventory_management.md`, and index it into your knowledge graph automatically.
3. **Verify the New Knowledge:**
   Open `references/safety_stock_inventory_management.md` to inspect the source URLs, then ask a follow-up question in `KERNEL >` and check that the `Citations` footer now points to your new reference file.
