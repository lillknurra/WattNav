# Agent instructions

## Start and scope

- Git is authoritative for source and history. Issues and PRs own task scope and progress.
- Read this file, the active issue/task, and relevant sections of DEVELOPMENT.md.
  Consult architecture and project-specific constraints when relevant.
- Before editing, verify repository root, actual branch, HEAD, upstream and worktree.
  Protect existing user changes; stop if state or authorization is unclear.
- At task start and finish, report the repository, absolute working directory,
  active branch and whether the ordinary checkout or a worktree is used. Repeat
  when any of these change. Report changed paths relative to the verified root.
- Use the user's ordinary local checkout with a separate branch for each
  approved task by default. A branch does not require a separate directory.
  Check for active sessions using the same directory before editing; separate
  chats can share files. Never switch branches if that risks existing work.
- Use a separate worktree only for a clear isolation need. State its reason,
  path and branch before creating one and obtain owner approval when needed.
  Never move ongoing work automatically or clean up existing worktrees without
  verified integration or explicit owner approval.
- Work on one bounded task. Avoid unrelated cleanup and speculative refactoring.
- Never reset user changes, force-push or rewrite published history.

## Agent delegation and model budget

- The primary agent is the orchestrator. Keep it on the configured lightweight
  model and low reasoning effort; it triages, assigns work, checks results and
  reports decisions. Do not escalate the orchestrator just because one subtask is hard.
- The project-scoped settings in `.codex/config.toml`,
  `.codex/agents/routine.toml` and `.codex/agents/specialist.toml` configure
  `gpt-6-luna` / `low` for the orchestrator and standard/routine agent, two
  concurrent threads, and `gpt-6.2-sol` / `high` for the specialist. These are
  repository configuration values, not evidence of the model or reasoning
  actually selected by a client at runtime. Verify runtime separately when it
  matters and use only available models.
- Start with one agent. Do not delegate routine Git status, branch, diff,
  commit or PR metadata work to a stronger model. Use the `routine` agent only
  when a bounded routine task benefits from a separate context.
- Delegate only independent, well-scoped work. Do not have agents edit the same
  files in parallel. Set a clear deliverable and ask for a concise evidence-based
  summary; keep concurrency to the configured limit.
- Route simple documentation, Git metadata and repeatable checks to the
  lightweight `routine` agent. Handle ordinary isolated code changes with the
  default lightweight setup unless complexity justifies more.
- Use the `specialist` agent only for a bounded task involving difficult
  cross-component reasoning, authentication, security, architecture or a
  high-risk review. It uses a stronger model and higher reasoning effort.
- Subagents add token use. Skip them when one agent can finish the task cleanly.
  Choose only models available in the active client; if a configured model is
  unavailable, use the simplest available model and keep the same routing policy.
- Agent delegation does not grant authorization. Follow the approval gates below.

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
- Keep EV charging plans as WattNav-local simulation. Preserve manual vehicle
  assignment and stable entity/config-entry identifiers. WattNav observations
  of Volkswagen, Peugeot/Stellantis, Easee and Equalizer, and any Solis/Dyness
  equipment or existing protections around WattNav, must not become physical
  commands or be modified as a side effect of workflow changes.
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

## Agent permissions and local tools

- Auto-Review and Default Permissions use the same initial workspace sandbox in
  the built-in Codex Agent Host. Auto-Review may approve or deny eligible
  additional-access requests and can make mistakes; use it for approved work
  only when supported and explicitly selected. Default Permissions leaves
  those requests for manual review. These settings do not grant project-action
  authorization and do not describe other agent platforms.
- Do not set Full Access, `danger-full-access`,
  `approval_policy = "never"`, or blanket command approvals as project
  defaults. Do not change global VS Code or Codex settings.
- Persistent Codex command rules are experimental and version-dependent.
  Prefix rules also match later arguments and do not constrain a working
  directory or repository; `allow` runs outside the sandbox. Never install
  optional rules automatically. Keep `git status` prompt-only in any rule
  example because it may refresh index data or invoke configured behavior.
- When a tool appears missing, check the working directory and environment,
  then `command -v git`, `git --version`, and (on macOS, if relevant)
  `xcode-select -p`. Distinguish sandbox, PATH and actual tool failures. Request
  only scoped execution permission and repeat only checks that were blocked.
  Use normal PATH; do not force `/usr/bin/git` or install system tools
  automatically.
