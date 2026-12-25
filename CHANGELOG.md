# Changelog

## 0.1.2 - 2026-12-26 (experimental)

- Recognize Volkswagen account consent and terms prompts without automatically
  submitting or skipping them. Continue to try direct sign-in first.
- Distinguish explicit credential rejection, unexpected authentication flows
  and temporary service errors; avoid exposing identity URLs or page content.
- Improve Swedish and English onboarding and reauthentication feedback.
- Add an offline energy data model and validation foundation (EO-1), including
  explicit source timestamps, data quality and price interval validation.
  No optimizer execution, energy control or additional integration setup.
- Add synthetic authentication regression tests. Live Volkswagen account and
  Home Assistant lifecycle validation remain outstanding.

## 0.1.1 - 2026-12-25 (experimental)

- Bootstrap correction: sort manifest keys for hassfest and add repository topics.
- No changes to telemetry, authentication, polling or control behavior.

## 0.1.0 - 2026-12-25 (experimental)

- Standalone WattNav integration for Volkswagen passenger vehicles.
- Guided account, vehicle and continuous-request onboarding.
- Read-only SOC, plug, charging and range sensors with source timestamps,
  diagnostics, shared coordinator, bounded downloads and backoff.
- Swedish/English configuration screens; synthetic tests and privacy-minimising
  local request-probe tooling.
- MIT licensing, public repository and Marketplace-compatible installation files.
- The portal request still requires owner action. No automated request writes,
  no control commands, no live Volkswagen or HA runtime validation yet.
