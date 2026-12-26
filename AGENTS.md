# Agent instructions

## Start and scope

- Git is authoritative for source and history. Issues and PRs own task scope and progress.
- Read this file, the active issue/task, and relevant sections of DEVELOPMENT.md.
  Consult architecture and project-specific constraints when relevant.
- Before editing, verify repository root, actual branch, HEAD, upstream and worktree.
  Protect existing user changes; stop if state or authorization is unclear.
- Work on one bounded task. Avoid unrelated cleanup and speculative refactoring.
- Never reset user changes, force-push or rewrite published history.

## Quality and evidence

- Add or update focused tests as appropriate; run the applicable project checks.
- Review the full diff, exact changed/staged paths, whitespace and sensitive data.
- Report evidence by class: PASS, FAIL, INCONCLUSIVE or NOT RUN.
  Build/CI success does not establish runtime, installation or physical behavior.
- Keep secrets, private data and sensitive logs out of Git and PRs.
- Preserve relevant failed evidence; reuse accepted checks only when inputs match.
- Keep documentation focused on durable decisions, not duplicated Git state.

## Authorization

- Implement only the approved task. Commit, push and PR creation require explicit
  authorization; they may be granted together within a bounded task.
- Merge and release require explicit owner approval after review; both may be
  approved together for the exact reviewed candidate, conditional on green CI
  and verified main. Production deployment and real-device or external control
  always require their own explicit approval.
- For a planned release, include code, tests, relevant documentation, changelog
  and version changes in one branch and PR; avoid a separate release-only PR.
- Never bypass required checks, branch protection or project-specific safety gates.
- Do not start a proposed follow-up automatically.

## Finish

Report changed files, validation results (including unrun checks), risks or
limitations, and the next decision. Verify the remote ref after authorized push.
Use concise PR evidence and links; no mandatory handoff or state-lock patch.

## WattNav-specific constraints

- Keep `custom_components/wattnav` as the sole integration root and preserve
  entity/unique IDs across compatible releases.
- The 0.1.x baseline is read-only and experimental. Do not add vehicle wakeups,
  automatic request creation/renewal/deletion, consent actions or electrical
  control without an explicitly approved design and tests. Owner consent must
  remain owner-operated. Leave existing charger/battery protection in charge
  until control is separately validated, approved and opted in.
- Never store real credentials, API tokens, vehicle identifiers, addresses, raw
  exports, HARs, HA config entries or home telemetry in this public repository.
  Use synthetic, non-identifying fixtures. Preserve upstream license notices.
- Model source timestamps and data quality explicitly. Treat missing, stale
  and ambiguous values as uncertain, never as zero or fresh defaults. Check
  source age at decision time; a polled freshness flag alone is insufficient.
- Use async network I/O; bound sizes, use one coordinator per account/vehicle,
  back off on temporary errors; never log auth or personal data.
- Run existing unit tests, Python compilation and JSON checks. Do not claim real
  HA or vehicle validation unless observed. Do not bypass hassfest or Marketplace.
- Keep manifest version, changelog, tag and release notes consistent. Publish
  only after required tests and explicit owner authorization.
