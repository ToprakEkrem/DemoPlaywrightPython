# Playwright Test Agents: how they would fit this project

| Document | AZM-NOTE-001 |
|---|---|
| Version | 1.0 |
| Status | Proposal |

## 1. What the agents are

Playwright (Node.js, since v1.56) ships three AI agents that an AI coding tool (Claude Code,
VS Code Copilot, Codex, OpenCode) can run. They are set up with
`npx playwright init-agents --loop=<tool>`, which writes the agent definitions (instructions plus
Playwright MCP tools) into the repository.

| Agent | Input | Output |
|---|---|---|
| 🎭 **Planner** | A request ("plan the publication workflow"), a seed test that opens the app, optionally a requirements document | A Markdown test plan in `specs/`: scenarios, steps, expected results, test data |
| 🎭 **Generator** | A plan from `specs/` | Playwright test files in `tests/`. Selectors and assertions are verified live in a browser while generating. |
| 🎭 **Healer** | The name of a failing test | A repaired, passing test (e.g. an updated locator or wait), **or the test marked as skipped** when it concludes the application itself is broken |

They can run one at a time or chained: plan → generate → heal.

## 2. Why they are not used in this repository

The agents generate and repair **Playwright Test** code (TypeScript/JavaScript). They are not
available for Playwright for Python, and this project's UI suite is written in Python (pytest +
Playwright), because the job profile asks for Python and it lets API, UI and performance tests
share one stack, one set of fixtures and one traceability mechanism.

Adding a second, TypeScript test project only to use the agents would split the test code base
in two. That decision should be made per project, not for a demo.

## 3. How I would use them on a TypeScript project

The agents speed up the *mechanical* part of test automation. In a regulated project the
*responsibility* stays with the test engineer, so each agent gets a review step:

| Step | Agent | Human control (why) |
|---|---|---|
| 1. Plan | Planner, given the requirement baseline (`system-requirements.yaml`) as its requirements document | The test engineer reviews the plan **against the requirements**: are all REQ-IDs covered, are boundary values and negative cases included, does every scenario trace to a requirement? The plan is versioned in Git like any test specification. |
| 2. Generate | Generator, one plan at a time | Code review like any other change. Generated tests must carry their requirement ID (in TypeScript: a `@REQ-011` tag or annotation) so the traceability gate keeps working. Locators must follow the project's conventions (roles, labels, `data-testid`). |
| 3. Heal | Healer, on failing tests | **Every healer patch is reviewed before merge, never applied automatically.** A healer that "fixes" a test by loosening an assertion can hide a real defect. |

### The main risk: healing away a real defect

The healer is designed for *test* problems: a renamed button, a moved element, a timing issue.
It cannot know whether a changed behaviour is intended. Examples from this project where
"healing" would be wrong:

* DEF-001: the API answered `500` instead of `422`. Changing the expected status would have
  hidden a High-severity defect.
* A viewer suddenly seeing an **Edit** button is a permission defect (REQ-002), not a selector change.

Rules I would apply:

1. A healer change to an **assertion** (expected value, status code, count) is treated as a
   change to the test specification and needs explicit approval, with a reason linked to a
   requirement change or a defect.
2. A healer change to a **locator or wait** is a normal code-review item.
3. A test the healer marks as **skipped** ("functionality is broken") becomes a defect report,
   never a silent skip. The traceability gate already fails on non-executed tests
   (`--require-executed`), so a skip cannot slip into a release unnoticed.

## 4. What could be used with the Python suite today

* **The planner's output is language-neutral.** A Markdown test plan can be reviewed against the
  requirements and implemented by hand in Python. That uses the agent for exploration and test
  design while keeping one test code base.
* **Playwright MCP** (the browser tools behind the agents) works with any AI assistant,
  independent of the test language. It is useful for exploratory sessions and for drafting
  page objects, which are then reviewed and committed like hand-written code.

## 5. Summary

| | |
|---|---|
| Value | Faster first drafts of plans and tests; less time spent on broken locators |
| Limits | Node.js / TypeScript only; generated tests need the same review as hand-written ones |
| Risk | Healing can hide real defects; mitigated by review rules and the traceability gate |
| Fit for this project | Not adopted: Python suite. Planner output and Playwright MCP are usable as aids. |
