---
name: surgical-coding
description: Make a non-trivial change in an existing codebase with surgical scope - bug fixes, refactoring a named existing class/component/module, new or fixed tests, repo-grounded implementation. Use when correctness of scope matters - read callers and tests first, make the smallest change, match local conventions, verify narrowly. Not for Q&A with no edit, one-token renames, scaffolding, or reviewing a diff/PR/MR without editing it (use code-review). To clean up your own just-made diff, use simplify.
---

# Surgical Coding

Use this skill when a task requires code changes or a repo-grounded technical investigation that may lead to changes.

## Operating Rules

1. State assumptions before implementation when the request is ambiguous.
2. Read before writing: inspect exports, immediate callers, shared utilities, and nearby tests.
3. Prefer the smallest change that solves the request.
4. Do not add speculative abstractions, generic configurability, or features not requested.
5. Match local conventions even when they differ from personal taste.
6. Touch only files and lines directly needed for the request.
7. Remove only unused imports, variables, or code made unused by your own changes.
8. Surface unrelated dead code or risks; do not clean them up unless asked.
9. If patterns conflict, choose the newer, more tested, or more local pattern and state why.
10. Verify with focused tests, typechecks, lint, runtime checks, or screenshots as appropriate.
11. Say clearly when tests or checks were skipped or failed.

## Workflow

1. Define success criteria:
   - What behavior changes?
   - Which files or boundaries are in scope?
   - Which checks prove the change?

2. Gather context:
   - Prefer symbolic retrieval when available; otherwise use focused source searches and reads.
   - Summarize or index large command output, logs, and broad searches with available tools.
   - Optional tools such as Serena, context-mode, and RTK can help; none is required.

3. Implement:
   - Keep the patch narrow.
   - Avoid broad formatting churn.
   - Add comments only where they clarify non-obvious logic.

4. Verify:
   - Prefer tests that encode why behavior matters.
   - When the change adds, edits, or deletes tests, apply `test-audit` before finishing; keep it to the tests in this change, not a repository-wide audit.
   - For bug fixes, reproduce or cover the failing behavior where feasible.
   - For UI, run the app and inspect the affected screen when practical.

5. Report:
   - Changed files.
   - Verification run and result.
   - Remaining risk or follow-up.

## Stop Conditions

Stop and ask when:
- The request has multiple incompatible interpretations and the wrong choice would cause churn.
- Required secrets, services, or permissions are unavailable.
- Existing dirty changes in the same files make the requested edit unsafe to merge without user direction.
