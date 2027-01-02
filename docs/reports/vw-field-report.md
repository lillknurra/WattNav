# WattNav field report

The WattNav device includes a diagnostic button named **Create field report**.
Press it after WattNav has received a Volkswagen dataset. It creates or replaces
this file in the Home Assistant configuration directory:

`/config/wattnav/field_report.json`

Use the Home Assistant File editor add-on or another existing file access method
to download that specific file and attach it to a support conversation. Do not
attach the original Volkswagen ZIP or a HAR capture.

The report contains field UUIDs, only allowlisted signal paths, JSON value types,
and bounded enum tokens for charge state, plug state, range units and selected
charging settings/statuses. It does
not include VIN, account data, timestamps, numeric telemetry values, arbitrary
field names, filenames, URLs, credentials or raw dataset content. The file is
created only when the button is pressed and is replaced on the next press.
