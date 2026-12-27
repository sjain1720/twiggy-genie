# Twiggy Genie — Codex Setup Pack

This workspace contains project-specific Codex instructions, planning documents, the original dataset, and the Phase 2 API/web foundation.

## Install into your project
1. Create/open your `twiggy-genie` project folder in VS Code.
2. Extract the contents of this ZIP into the project root, preserving hidden directories such as `.agents/`.
3. Put the original dataset files under `dataset/` without changing their contents:
   - `README.md`
   - `restaurants.json`, `restaurants.csv`
   - `dishes.json`, `dishes.csv`
   - `intents.json`
4. Open the project root folder in VS Code (not just an individual file).
5. Start a new Codex session after the files are in place.
6. Choose read-only permissions for the first analysis task. Paste `docs/PROMPT_00_ANALYSIS.md` into Codex.
7. Review Codex's report here before approving any implementation.

## Recommended Codex permission approach
- Initial analysis: `read-only` sandbox.
- Approved implementation later: `workspace-write` with approval prompts/on-request.
- Do not use full-access or bypass-approval modes.
- Keep network access restricted unless a specific dependency/documentation action is approved.

## Git restriction
`AGENTS.md` prohibits all Git commands. The optional `codex-user-rules/default.rules` adds a forbidden prefix rule for `git` and `git.exe`. To install it, copy it to `~/.codex/rules/default.rules` (merge with any existing rules rather than overwriting them), then restart Codex. Rules are an additional safeguard, not a perfect OS-level guarantee against every indirect invocation or shell obfuscation. Keep approval controls enabled and reject any Git-related command. Codex workspace sandbox also protects `.git` from writes in standard workspace-write mode, but this does not mean all read-only Git commands are blocked.

## Current decisions
The user selected VS Code/Codex extension, local PostgreSQL for development, and Gemini API preference. The approved stack and Phase 2 version pins are recorded in `docs/TECHNICAL_DECISIONS.md`. Run the local commands in `apps/README.md`; database migrations and seeding require an explicit local `DATABASE_URL` and are never performed automatically.
