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
  `custom_components/wattnav/`. The experimental 0.1.x line is read-only.
- Use synthetic data and mocked providers; keep real HA config, identifiers,
  credentials, datasets and HARs outside the public repository.
- Preserve the existing CI workflow at `.github/workflows/validate.yml`.
  It runs unit tests, compilation, JSON validation, hassfest and Marketplace/HACS.
- Review safety, data handling, existing automations and upstream licenses.
  Functional changes require scope-appropriate HA lifecycle validation and,
  where applicable, a separately authorized real owner/device test.

### Local checks

Use a local virtual environment with Python 3.12 (the CI version) and install
`aiohttp` if needed. Run from the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components tools tests
python3 -c 'import json,pathlib; [json.loads(p.read_text()) for p in pathlib.Path(".").rglob("*.json") if not any(x in p.parts for x in (".git", ".venv"))]'
git diff --check
```

These checks do not prove HA installation, authentication, actual Volkswagen
telemetry or physical control. Record such checks as NOT RUN unless observed.
A pre-existing failing CI check is still a failure; document it and resolve it
in a scoped issue, do not disable or bypass it. A review PR may show this
failure, but it does not authorize merge with failing required checks.

### Release and deployment

Use semantic versioning; release tags match the manifest (e.g. `0.1.1`).
Prepare synchronized manifest, version references, CHANGELOG and release notes
in the same PR as the planned functional release, not for ordinary documentation
commits (Project-Template 2.2). Use GitHub Releases (prerelease for experimental
builds) from the exact merged commit after required main CI and explicit owner
release approval; use Marketplace's update/install flow. Validate the
installed version on the target HA. No automatic deployment from branch pushes.

Before changing account/consent flows, vehicle commands or energy control,
obtain a separate design, test and owner opt-in decision. Existing charger and
battery protection remains authoritative until an approved transition. Owner
must perform real consent actions; never create or renew requests automatically
without a verified, permitted approach and explicit consent. Treat stale or
ambiguous telemetry as unknown, not as permission to control equipment.
