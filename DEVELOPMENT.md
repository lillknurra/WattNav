# Development workflow

GitHub is the source of truth. ChatGPT supports requirements and design;
Codex in the local checkout implements and checks; the owner decides what ships.

## 1. Define

Use an issue for normal or critical tasks: goal, scope/non-goals, acceptance,
risk and required checks. A small isolated change may use a PR directly.
Choose one coherent task; no mandatory numbering of intermediate patches.
Decide whether it targets a release before opening the PR.

## 2. Implement

From the verified repository, inspect actual state before modifying files:

```bash
git fetch origin --prune
git status -sb
git branch --show-current
git rev-parse HEAD
git rev-parse origin/main
```

Protect existing work; do not switch/reset a dirty checkout blindly. Branch from
the accepted baseline using feature/, fix/, docs/ or experiment/. Make the
smallest coherent change, and add or update targeted tests. For a planned
release, prepare relevant documentation, changelog and synchronized version
metadata on the same branch before review and PR creation.

### Ordinary checkout, task branches and sessions

Use the ordinary local repository checkout and a separate branch for each
approved task by default. A task branch does not require a separate physical
working directory. The recommended VS Code Agents setup is:

| Setting | Recommended value |
|---|---|
| IDE/interface | Visual Studio Code, VS Code Agents |
| Agent | Codex |
| Execution environment | This Computer |
| Git isolation | Branch |
| Working directory | Ordinary local repository checkout |
| Orchestrator | GPT-6 Luna, low reasoning |
| Permissions | Auto-Review if supported and explicitly selected, or Default Permissions with scoped approvals |

These are portable recommendations, not requirements on other IDEs, operating
systems or agent platforms. Before work, report the repository, absolute
working directory, active branch and ordinary-checkout/worktree status. Repeat
when location or branch changes and at task finish; list changed paths relative
to the verified root. Check for active sessions using the same directory before
editing: separate chats do not isolate shared files. Never change branches if
that could disturb existing work.

In VS Code Insiders, `"sessions.useWorktree": false` only affects the initial
**New Worktree** choice when no code-isolation choice has previously been
saved. VS Code can remember an earlier isolation choice across workspaces, so
this setting does not guarantee that an active session uses Branch isolation.
It is version-dependent. Check the actual session choice and Git branch. An
owner may set this user preference manually; agents must not edit global VS
Code settings, profiles or local user configuration.

Use a worktree only when it materially helps with concurrent independent work,
implementation comparisons, isolated experiments, a separate build/test
environment or avoiding disruption to approved work. State the reason, path
and branch before creating one and obtain owner approval when needed. Do not
move ongoing work automatically. Before any cleanup, inventory worktrees and
protect tracked, untracked, ignored and local configuration files. Verify
integration or obtain explicit owner approval; never force-remove or manually
delete a worktree directory.

### Codex permissions and persistent command rules

For the built-in Codex Agent Host, Auto-Review and Default Permissions share
the same initial workspace sandbox. Auto-Review delegates eligible requests
for additional access to an automatic reviewer that can approve or deny and
can make mistakes. Use it for approved work only when supported and explicitly
selected. Default Permissions is appropriate when those requests should remain
for manual review. Codex presets do not describe Copilot, Claude or another
harness. Neither a permission preset nor a command rule authorizes a project
action.

Full Access is not a recommended default: disabling the sandbox exposes disk
and network access, including connected private files, production systems and
mounted shares. Never add Full Access, `danger-full-access`,
`approval_policy = "never"` or blanket command approvals as a project default.
Do not change global VS Code or Codex settings.

Codex persistent command rules in `.rules` files are experimental and
client/version-dependent. A prefix can match subsequent arguments; it is not
an exact argument-list, working-directory or repository boundary. `allow`
runs a matching command outside the sandbox, so the sandbox remains the access
boundary. Project-layer rules require a trusted project. Consider rules only
in a trusted local environment after owner review. Do not install them
automatically, add them as repository policy or change existing rules. The
Project-Template `docs/examples/codex-git-readonly.rules` is reference material
only; it does not authorize all Git/GitHub operations. In particular, keep
`git status` prompt-only in any documented rule example because it may refresh
the index or invoke configured behavior such as fsmonitor. If a client does
not support these rules, document that limitation rather than bypassing it.

### Local tool troubleshooting

When a basic tool appears missing, check the working directory and execution
environment, then run `command -v git` and `git --version`; on macOS, run
`xcode-select -p` when relevant. An error message alone does not distinguish a
sandbox denial, a PATH problem and genuinely missing tools. Request only scoped
execution permission under the selected permission mode, repeat only checks
that were blocked, and resume after the local baseline is verified. Use normal
PATH; do not force `/usr/bin/git`, reinstall system tools or use broad remote
GitHub inventory as a workaround for a blocked local command.

## 3. Route agents proportionally

Keep the primary agent as a lightweight orchestrator with low reasoning effort.
It classifies the request, keeps the task plan, routes only justified work,
checks returned evidence and produces the final summary. Start with one agent;
the model is a project default, not an instruction to spend tokens on delegation.

Use the lightweight routine agent for small documentation edits, Git metadata
and repeatable checks. Ordinary, bounded implementation stays on the lightweight
default unless the work needs deeper reasoning. Call the stronger specialist
only for a clearly bounded, difficult or high-risk task such as authentication,
security, architecture or a critical review. The orchestrator remains lightweight
while that agent works.

Delegate only when tasks are independent and the result is worth the added
tokens and coordination. Do not assign overlapping edits. Keep the configured
concurrency limit, request concise summaries with evidence, and integrate and
validate all changes in the primary thread. If the selected model is unavailable
in the current client, choose its simplest available equivalent without
escalating routine work.

## 4. Review

Run relevant checks and inspect the complete diff; stage only scoped paths.
Use `git diff --check`, `git diff --cached --check`, staged names/statistics
and the full staged diff. Record actual outputs and limitations in the PR.
If authorized, commit, push and open a PR in one bounded phase; verify remote
head matches the reviewed commit. Prefer normal local Git. If local remote
transport is unavailable, an atomic Git object/tree/commit/ref transaction is
an acceptable fallback after validating exact source bytes.

| Risk | Example | Minimum verification |
|---|---|---|
| Small | Copy, isolated CSS, docs | Diff, relevant check, short PR |
| Normal | Bug, feature, provider | Issue, tests, CI, review |
| Critical | DB migrations, authentication, OTA, electrical control | Explicit design, safety review, offline checks, staged/live plan, rollback and separately authorized operation |

Use PASS, FAIL, INCONCLUSIVE or NOT RUN per evidence class. Never treat a
successful build as a successful installation or live device test. Keep failed
evidence and sanitize long logs; store long artifacts outside Git, link them.
A missing mandatory check blocks acceptance; do not bypass CI.

## 5. Approve and merge

Owner explicitly approves merge after review and required checks. Merge and
release may be approved in one decision for the exact reviewed candidate,
conditional on required checks and verification of merged main. Verify
merged main afterwards. Update only durable decisions or external deployment
status, not parallel handoff files. A separate lock/finalization patch is not
required. Do not mark an issue complete while its own acceptance criteria are
unmet; track independent physical validation in a linked issue.

## 6. Release when needed

One release identity corresponds to an exact source commit and artifact(s).
Update version/changelog coherently; preserve project tag conventions and
licenses. Test packaged artifacts in the appropriate non-production environment.
Record any limitations and a rollback plan when relevant. Normally one release
requires one PR: publish the verified merged commit after required main CI
passes and explicit release approval is in place. A separate release PR is
appropriate when bundling previously merged changes or when a distinct release
preparation is genuinely needed; record the reason. Production deployment and
real-device or external control operations require their own explicit approval.
Never deploy automatically on ordinary branch pushes.

## WattNav-specific verification

- Integration domain: `wattnav`; keep the sole integration root under
  `custom_components/wattnav/`. The experimental 0.1.x baseline and external
  device observations are read-only. EV schedules, profiles, charger caps and
  dashboard actions are WattNav-local simulations, not physical commands.
  Keep manual vehicle/charger assignment and preserve stable config-entry/entity
  unique IDs.
- Preserve source timestamps and data quality; missing, stale or ambiguous
  values remain unknown, not zero or permission to act. Check source age at
  decision time.
- Preserve the existing Volkswagen and Peugeot/Stellantis authentication and
  owner-consent boundaries, and the read-only Easee and Equalizer integrations.
  Leave Dyness EV Protection, Easee/Solis integrations, Home Assistant
  configuration and other external protections untouched. Solis/Dyness future
  planning does not authorize integration or electrical control.
- Use synthetic data and mocked providers; keep real HA config, identifiers,
  credentials, datasets and HARs outside the public repository.
- Preserve the existing CI workflow at `.github/workflows/validate.yml`.
  It runs unit tests, compilation, JSON validation, frontend browser regressions,
  hassfest and Marketplace/HACS.
- Review safety, data handling, existing automations and upstream licenses.
  Functional changes require scope-appropriate HA lifecycle validation and,
  where applicable, a separately authorized real owner/device test.

### Local checks

Use a local virtual environment with Python 3.14 (the CI version) and install
`aiohttp` if needed. Run from the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components tools tests
python3 -c 'import json,pathlib; [json.loads(p.read_text()) for p in pathlib.Path(".").rglob("*.json") if not any(x in p.parts for x in (".git", ".venv"))]'
npm ci
npx playwright install chromium
npm run test:frontend
git diff --check
```

Frontend screenshots are rendered from the synthetic HA fixture at 390, 768,
1280 and 1920 px in both color schemes. Automated screenshot comparisons use
fixed viewport captures and platform-specific baselines under
`docs/images/wattnav-v0.3.6/comparison-<platform>` because Chromium text
rasterization differs between macOS and Linux. Full-page render evidence and the
broad state gallery are captured separately and uploaded by CI. The committed
PNGs under `docs/images/wattnav-v0.3.6` are proposed visual baselines: review
each changed image before accepting it. To deliberately regenerate the current
platform's comparison and full-page baseline images, run
`npm run update:visual-baselines` locally after `npm ci`; never regenerate
baselines automatically in CI. CI requires all twenty full-page and viewport
screenshots as artifacts. The fixture's grid is not evidence of Home Assistant
Sections placement, and neither fixture rendering nor screenshots prove
installation in isolated or owner HA.

These checks do not prove HA installation, authentication, actual Volkswagen
telemetry or physical control. Record such checks as NOT RUN unless observed.
A pre-existing failing CI check is still a failure; document it and resolve it
in a scoped issue, do not disable or bypass it. A review PR may show this
failure, but it does not authorize merge with failing required checks.

### Release and deployment

Use semantic versioning; release tags match the manifest (e.g. `0.1.1`).
Prepare synchronized manifest, version references, CHANGELOG and release notes
in the same PR as the planned functional release, not for ordinary documentation
commits (Project-Template 2.3.0). Use GitHub Releases (prerelease for experimental
builds) from the exact merged commit after required main CI and explicit owner
release approval; use Marketplace's update/install flow. Validate the
installed version on the target HA. No automatic deployment from branch pushes.

Before changing account/consent flows, vehicle commands or energy control,
obtain a separate design, test and owner opt-in decision. Existing charger and
battery protection remains authoritative until an approved transition. Owner
must perform real consent actions; never create or renew requests automatically
without a verified, permitted approach and explicit consent. Treat stale or
ambiguous telemetry as unknown, not as permission to control equipment.
