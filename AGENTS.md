# WattNav development instructions

- Keep `custom_components/wattnav` as the sole integration root and preserve
  entity/unique IDs across compatible releases.
- Read DEVELOPMENT_WORKFLOW.md before edits. Work in a branch for changes after
  the initial bootstrap; use focused commits and documented releases.
- The initial 0.1.x baseline is read-only. Do not add vehicle wakeups, account
  consent actions or electrical control without an approved design and tests.
- Never store real credentials, API tokens, vehicle identifiers, addresses, raw
  exports, HARs, HA config entries or home telemetry in this public repository.
  Use synthetic, non-identifying fixtures. Preserve upstream license notices.
- Model source timestamps and data quality explicitly. Treat missing, stale
  and ambiguous values as uncertain, never as zero or fresh defaults.
- Use async network I/O; bound sizes, use one coordinator per account/vehicle,
  back off on temporary errors; never log auth or personal data.
- Run unit tests, Python compilation and JSON checks. Do not claim real HA or
  vehicle validation unless observed. Report changed files and limitations.
- Keep manifest version, changelog, tag and release notes consistent. Publish
  only after tests and owner authorization. No automatic protected-branch
  rewrites or secret-bearing logs.
