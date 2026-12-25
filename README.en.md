<p align="center"><img src="docs/images/logo.svg" width="64" height="64" alt=""></p>

<h1 align="center">AI Development Workflow</h1>

<p align="center"><strong>Keep AI coding on track. Make every change verifiable.</strong></p>

<p align="center">
  <a href="https://github.com/xiewxin/ai-development-workflow-skill/releases/latest"><img src="https://img.shields.io/github/v/release/xiewxin/ai-development-workflow-skill" alt="Latest release"></a>
  <a href="https://github.com/xiewxin/ai-development-workflow-skill/actions/workflows/publication-check.yml"><img src="https://github.com/xiewxin/ai-development-workflow-skill/actions/workflows/publication-check.yml/badge.svg?branch=main" alt="Publication checks on main"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6667aa" alt="MIT License"></a>
</p>

[繁體中文](README.md) · English

An Agent Skill for **Codex** and **Claude Code**. Compare a Git diff with the request to spot scope creep and missing tests. Start with a single review or follow the full workflow from planning through implementation, verification and final review.

[Install](#installation) · [Example](#discount-code-review) · [Modes](#four-modes) · [Workflow](#full-workflow) · [Architecture](#external-workflow-integration) · [Update](#advanced-setup-and-updates)

## Installation

With Node.js and `npx` available, run this command. Follow the prompts to select your agent, scope (project or global) and installation method (symlink or copy).

```bash
npx skills add xiewxin/ai-development-workflow-skill --skill ai-development-workflow
```

Open a new session in a project with pending changes. Start with a **read-only review**.

```text
Use ai-development-workflow to review my pending changes, including untracked
files. Identify possible regressions and missing tests with file and line
references. Do not edit or commit anything.
```

No pending changes? Try the [discount example](#discount-code-review) · [Other installation options](#advanced-setup-and-updates)

## Discount code review

Does a new test method prove the order total is correct? The [sample spec](tests/fixtures/example-app/requirements/order-discount.md) covers valid, invalid, expired and omitted codes. In [review.diff](tests/fixtures/example-app/review.diff), the new test contains only a comment about checking a valid code.

`tests/OrderServiceTest.php`

```diff
+    public function testAppliesDiscount(): void
+    {
+        // 僅驗證正常折扣碼。
+    }
```

> **Illustrative review findings**
>
> - `testAppliesDiscount()` contains a comment but no assertion about the total. The original test never checks that omitting a code leaves the amount unchanged.
> - The diff shows no error handling or tests for invalid and expired codes. Check the actual validation path.
> - The controller queries a repository directly, against the sample project’s layering rules. Move discount handling into the service and check whether it can reuse `PromotionService::validateCode()`.

This fictional example is based on the fixture. Actual model output may vary. [Project rules](tests/fixtures/example-app/AGENTS.md)

<details>
<summary>Try the sample review</summary>

Download or clone this repository. Start a session at its root and paste this prompt.

```text
Use ai-development-workflow for a read-only review of
tests/fixtures/example-app/review.diff. Check the sample project’s
requirements/order-discount.md, AGENTS.md and source files. List unmet
criteria, supporting evidence and missing tests.
```

</details>

## What does it help with?

| Situation | Workflow response |
| --- | --- |
| An edit touches unrelated behavior | Check each diff hunk against the approved scope and pause on deviations. |
| Work resumes after a break | Reconcile the chosen plan, worktree, changes and test evidence before continuing. |
| A green suite misses a requirement | Trace acceptance criteria to cases and observed results. |
| Documentation drifts from the code | Check module docs during planning and after verification. Update documents and indexes within the approved scope. |

## Four Modes

| Mode | When to use it | Output |
| --- | --- | --- |
| Planning | Before implementation | Design, scope, acceptance and steps |
| Test design | For an existing requirement | Data, boundaries, assertions and regression cases |
| Git diff review | Before a commit or during PR review | Prioritized findings with evidence |
| Full workflow | For end-to-end delivery | Approved plan, changes, verification and review |

Choose any mode independently. A standalone review is read-only by default. Explicit repair authorization covers confirmed issues within the current diff.

<details>
<summary>Copy prompts for planning, testing and delivery</summary>

```text
Use ai-development-workflow to plan the following change. Include scope and
acceptance criteria. Do not implement it yet.
```

```text
Use ai-development-workflow to design tests for the existing spec. Include
data, key assertions and regression cases. Deliver only the test design.
```

```text
Use ai-development-workflow for the following request. Present the plan for
approval before implementing, verifying and reviewing all changes.
If you need my input or approval, tell me the next step. Do not commit.
```

</details>

<details>
<summary>Mode details and handoffs</summary>

- **Requirement planning**: Define goals, boundaries, impact, reuse, risks, implementation slices, and acceptance criteria. Existing relevant domain context and ADRs are read when present, but never created just to satisfy the workflow.
- **Test design**: Cover applicable success, boundary, failure, and regression scenarios, then map them to automated and manual verification.
- **Git diff review**: Independently inspect Spec/scope compliance and Standards/engineering quality, then verify and deduplicate findings into stable `REV-*` IDs with high, medium, or low severity. Two independent reviewers split the work by default. The lead may review comments, formatting or display text alone if all changes are demonstrably nonfunctional and preserve meaning. It covers and discloses any review limitations. Reviewers finish all applicable checks and may report no findings. State the verdict once at the start, followed by findings, open questions, verification limits and remaining risks as applicable. Low severity findings do not trigger automatic fixes. With authorization, the agent applies at most one batch of fixes. Fresh reviewers then check the entire diff once and report any remaining issues.
- **Full workflow** starts with a plan, test design and any required interface contracts. Once the user approves the package, the agent implements the change, verifies it, records the evidence and reviews the complete diff.
- **Risk and authority** — Separate prerequisites for starting work from later integration needs. Both reviewers follow affected call paths. Only the relevant authorization and evidence of direct causation permit minimal test adjustments or regression fixes outside a general file list in the same repository. Explicit restrictions, read-only reviews and delegation limits still apply.
- **Execution records** — An optional [read-only package check](skills/ai-development-workflow/references/plan-package.md#唯讀校驗) uses the Python 3 standard library. Keep older packages intact. Verify ambiguous evidence manually and disclose limitations, including unavailable Python. A suite summary alone cannot prove individual cases. Distinguish the local snapshot from later versions and separate current failures from historical ones.

AI collaboration metrics and local timing are disabled by default. They are enabled only when the user explicitly asks for them or the target repository requires them.

### Starting with existing work

| What you have | What to ask | What you get |
| --- | --- | --- |
| An MR to inspect | “Review this MR against its target branch.” | A read-only review and a list of findings. |
| An MR to review and fix | “Review and fix this MR.” | By default the agent fixes confirmed high and medium severity issues within scope, runs relevant tests, and reviews the complete diff again. It pauses affected fixes for contract changes, scope expansion, destructive operations, or deviations from an approved plan. |
| A staffing question | “Two engineers, one with a day available. Help us split the work.” | Get responsibilities, dependencies, and open decisions. When implementation is requested, confirm which plan version is ready for approval. |
| An existing Matt or Superpowers spec | “Use this spec for test design only.” | One `test-design.md` referencing the spec, with acceptance criteria, cases, assertions, and verification steps. The agent reuses a matching draft package if available. When you request the full workflow, it completes the package in the same unapproved draft directory and seeks approval. |

</details>

## Full Workflow

Agree on scope before implementation. Investigate failed checks and verify repairs before delivery. Report any findings that require further authorization before attempting a fix.

![Plan, approve, implement, verify and review. Retest fixes and seek new approval for scope changes.](docs/images/workflow.en.svg)

The workflow pauses if approval or required inputs are missing. Approved documents stay unchanged. Execution results go in `execution.json`. Changes to scope, interfaces, or implementation steps require a new package and approval. See the [plan-package contract](skills/ai-development-workflow/references/plan-package.md) for identity, workspace isolation, and recovery rules.

- **Small fixes** may use shorter documents. Approval and verification still apply.
- **Resuming work** starts with checking the execution identity and worktree for the selected plan.
- **Parallel analysis** requires authorized, independent, read-only tasks. Implementation within one plan stays sequential.
- **Documentation checks** cover module documentation and indexes during planning and after verification.
- **A second review does not commit changes**. Local commits follow the approved policy.

## Requirement Planning Features

Each new plan has six core files. The workflow adds `contracts/` and `tasks/` only when it needs interface contracts or derived tasks.

```text
docs/plans/YYYY-MM-DD-<topic>/
├── design.md
├── delivery.md
├── implementation.md
├── test-design.md
├── manifest.json
├── execution.json
├── contracts/                 # Conditional interface artifacts
│   ├── api.md
│   ├── operation.request.schema.json
│   └── operation.response.schema.json
└── tasks/                     # Conditional approved-plan projections
    └── S-01.md
```

| Artifact | Purpose |
| --- | --- |
| `design.md` | Background, selected approach, architecture, data flow, and interfaces |
| `delivery.md` | Scope, current evidence, `AC-*`, and acceptance criteria |
| `implementation.md` | Exact files, steps, commands, expected results, and dependencies; the execution entry point |
| `test-design.md` | Test matrix, data, assertions, and planned `RUN-*` verification methods |
| `manifest.json` | Approval identity, formal-file SHA-256 hashes, and execution policies |
| `execution.json` | Actual status, commands, automated/manual evidence, deviations, and results |

<details>
<summary>API contracts, task derivation and traceability</summary>

- `contracts/`: create it only for interface changes without an existing authoritative source. Otherwise retain an exact source/version reference. Schemas provide Chinese field titles/descriptions, typed examples, and applicable Apifox mock rules; the same contract drives implementation acceptance. See [interface contracts and acceptance](skills/ai-development-workflow/references/api-contract.md).
- `tasks/`: absent by default; derive it from the approved plan only when parallel, cross-session, cross-repository, or high-risk isolation work needs it.
- `docs/plans/` is Git-ignored and must not be committed. Legacy flat plans are read-only inputs, never moved or deleted automatically; execution requires a new approved package.
- Keep small requests compact. Legacy documents retain the six core plan headings as historical reading guidance; new packages separate artifact responsibilities, and eligible small test designs can use five core test-design headings.
- Trace acceptance, Tasks, cases, data, and verification with `AC-* → S-* → T-* → D-* / RUN-*`. See [requirement planning](skills/ai-development-workflow/references/requirement-plan.md) and [test design](skills/ai-development-workflow/references/test-design.md).

</details>

## External Workflow Integration

One workflow coordinates the request. The native path works independently. Compatible external Skills can handle specific stages when authorized.

![Codex or Claude Code uses built-in capabilities or approved external Skills and checks the evidence before delivery.](docs/images/architecture.en.svg)

For example, Superpowers can assist with approved implementation and `agents-doc-maintainer` can maintain module documentation. If no optional Skill qualifies, use the native workflow.

<details>
<summary>Selection, handoff and permission rules</summary>

- Proactive discovery accepts only the current platform catalog metadata; an explicit invocation context retains the capability already invoked in the task. Discovery is not activation and does not scan installed Skills.
- With zero, one, or multiple capabilities pending verification, expand only the necessary contracts. Metadata filtering does not itself create a candidate: availability, authorization, side effects, ownership, and verifiable value must pass. Use the native workflow when none qualify.
- Model-invoked capabilities follow the platform contract. User-invoked capabilities provide one currently executable handoff action and pause, then revalidate the return. Show necessary handoff information only when the user must act, authorize, resolve a conflict, or safely resume across tasks.
- The cross-provider composition rule requires non-overlapping slots or an explicit upstream/downstream relationship and an artifact handoff contract. Formal artifacts keep one writable owner. A sufficient plan is not sent to a ticket generator by default; exit extra orchestration when one workflow already covers the request.
- The integration never installs, sets up, initializes, commits, archives, deletes, performs remote writes, or publishes automatically. Local commits follow the approved policy; push, PR, merge, release, deployment, and other remote writes still need separate authorization.

Superpowers can read `implementation.md` and execute the approved mode after passing the [compatibility matrix](skills/ai-development-workflow/references/plan-package.md#superpowers-相容性矩陣). Detailed rules live in [Skill orchestration](skills/ai-development-workflow/references/skill-orchestration.md) and [Provider integration](skills/ai-development-workflow/references/workflow-integration.md).

</details>

## Reference Timing and Productivity

- Metrics and timing are disabled by default; enable them only on explicit request or repository policy.
- The optional Python 3 standard-library helper records closed intervals locally, pauses for user/CI waits, and uses no background service or upload. Missing Python disables timing while the core workflow continues.
- Lock the corresponding PERT baseline before implementation. Only complete, comparable coverage produces a reference time-saving percentage; report partial or unknown coverage without turning it into whole-requirement savings.
- Measure time only; never collect, estimate, or report token usage. Added scope uses independent segments, and a new conversation does not resume old measurements.

When timing is enabled and the baseline is locked, try this prompt.

```text
Report the time saved using the locked PERT baseline and local measurements.
If coverage is incomplete, list the gaps and omit whole-project estimates.
```

Commands, optional ActivityWatch use, and evidence recording are defined in the [reference timing guide](skills/ai-development-workflow/references/reference-timing.md).

## Advanced setup and updates

<details>
<summary>Global installation and alternatives</summary>

To install globally for Codex and Claude Code:

```bash
npx skills add https://github.com/xiewxin/ai-development-workflow-skill.git \
  --skill ai-development-workflow \
  -g -a codex -a claude-code -y
```

Open a new conversation after installation so the tool can load the Skill.

### Ask your agent to install the Skill

```text
Follow https://github.com/xiewxin/ai-development-workflow-skill/blob/main/README.en.md#installation
to install ai-development-workflow. Confirm the agents and project or global scope first if I have not specified them.
```

Check for `npx` first. Once the user confirms the agents and scope, run `npx skills add` with `-a`, `-g` for global installs only, and `-y`.

### Codex built-in installer

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py" \
  --repo xiewxin/ai-development-workflow-skill \
  --path skills/ai-development-workflow
```

### Manual copy

For a first installation, run the appropriate command from the repository root. If the destination already exists, follow the update instructions below.

**Codex**

```bash
mkdir -p ~/.codex/skills
cp -R skills/ai-development-workflow ~/.codex/skills/ai-development-workflow
```

**Claude Code**

```bash
mkdir -p ~/.claude/skills
cp -R skills/ai-development-workflow ~/.claude/skills/ai-development-workflow
```

Codex and Claude Code share the same `SKILL.md` in the Agent Skills format.

</details>

<details>
<summary>Technology and compatibility</summary>

- Skill format: Agent Skills (`SKILL.md`)
- Supported tools: Codex and Claude Code
- Documentation formats: Markdown, JSON, JSON Schema, and YAML
- Publication validation: Bash and the Python 3 standard library
- Version control and review: Git

</details>

<details>
<summary>Update an existing installation</summary>

For skills CLI installations, choose the command that matches the installation scope.

**Project installation** (run from the project root)

```bash
npx skills update ai-development-workflow -p
```

**Global installation**

```bash
npx skills update ai-development-workflow -g
```

For a manual installation, review the new version and replace the existing Skill directory with the updated `skills/ai-development-workflow` directory. Open a new conversation after updating.

</details>

## Publication Validation

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
bash tests/test-validate-publication.sh
bash scripts/validate-publication.sh
git diff --check
```

<details>
<summary>Validation scope and language policy</summary>

In repository mode, the validator checks the public working tree while excluding `.git`, `.idea`, and the explicitly Git-ignored process-artifact directories `docs/plans/` and `docs/specs/`. Similar public directories remain in scope. It validates the Skill structure, metadata, timing script, relative Markdown links, required template fields, Traditional Chinese repository documents, and likely sensitive information, reporting only file paths, rules, and necessary line numbers without echoing matched content.

The Skill's interaction language follows the user. Generated files and code follow the target repository's rules and nearby conventions. The Traditional Chinese publication check protects this repository's public Chinese documents and does not impose that language on target repositories.

These checks validate public documents, templates, and validator behavior. Real interfaces, Provider calls, external approval, and workspace isolation need evidence from the corresponding task. Valid Schema examples or mocks do not establish acceptance of the real implementation.

### Language allowlist

If a public external contract requires exact wording, create a local `.publication-language-allowlist` at the repository root. Use one entry per line.

```text
<relative file path>|<exact contract term>
```

Blank lines and comments starting with `#` are ignored. Each entry allows only that term in that file. Checks for credentials, personal information, internal network details and local paths still apply. Keep the allowlist local.

</details>

## Security and Privacy

- Public examples use fictional, neutral data.
- Do not commit real business data, personal information, credentials, internal URLs, or local machine paths.
- Publication validation is a safety aid and does not replace manual diff review or GitHub Secret Scanning.

## License

This project is available under the [MIT License](LICENSE).
