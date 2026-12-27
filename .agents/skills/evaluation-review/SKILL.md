---
name: evaluation-review
description: Create reproducible end-to-end evaluations and review Twiggy implementation against requirements.
---


# Evaluation and Code Review

Use this skill for tests, eval harnesses, security review, requirement audits, and final verification.

- Use the provided 40 intent records as source cases; run at least 25 end-to-end, preferably all 40.
- Do not drop repeated request strings: profiles/cities differ and records are separate cases.
- Evaluate actual task outcomes and hard constraints, not merely whether the LLM produced plausible prose.
- Report task success, constraint violations, average tool calls, latency, and token/cost estimates with methodology.
- Never fabricate, extrapolate, or label unrun cases as passed.
- Include adversarial cases for every allergen, each diet, eggetarian behavior, prompt injections, closed restaurants, >₹2,000 confirmation, user isolation, and confirmation expiry/replay/cart mutation.
- Check exact API/MCP contracts and real-client interoperability.
- Classify findings by severity and cite affected files/tests.
- Do not modify code during review-only tasks.
- Never run Git.
