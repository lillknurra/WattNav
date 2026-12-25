# Development workflow

## Baseline

- Public repository: lillknurra/WattNav
- Integration domain: wattnav
- Semantic versioning; release tags match the manifest (e.g. `0.1.0`).
- Version 0.1.0: read-only, experimental Volkswagen provider; no command paths.

## Subsequent changes

1. Define issue/scope, acceptance criteria and risk.
2. Branch from the latest main (`feature/<short-name>` or `fix/<short-name>`).
3. Make isolated changes with synthetic unit tests, keep private configuration
   and dataset/HAR captures outside the repo.
4. Verify local tests, JSON, compilation, integration lifecycle against target HA,
   and where appropriate a real owner-authorized device. Document limitations.
5. Open pull request. CI validates build and Marketplace requirements; do not
   bypass errors. Review safety, data handling, existing automations and licenses.
6. Merge after owner approval. Update CHANGELOG and manifest version, publish
   a GitHub Release (pre-release for experimental builds), and use HA Marketplace
   update entity. Validate the installed version on the target HA.

Actual control modules require a separate validation and opt-in gate. Leave
existing charger/battery protection in charge until verified. No auto-deploy
on every branch push.
