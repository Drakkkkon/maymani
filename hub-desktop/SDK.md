# Hub SDK 1.0.0 — shared integration contract

The Python module hub_sdk.py has no external dependencies. It is bundled with Hub and can be vendored unmodified in other projects. It never sends diagnostic data over the network. The only network operations are explicit verified update downloads from the configured owner's repositories, under HTTPS and an allowlist with limits.

## Python

```python
import hub_sdk as sdk
sdk.install_error_hook("iArchive", "0.13.0")
sdk.notify(sdk.home_path(), "iArchive", "Готово", "Экспорт завершён.")
try:
    perform_operation()
except OSError as error:
    sdk.report_error("iArchive", "0.13.0", "background_task", error)
    raise
```

Call `sdk.read_manifest(url)`, `sdk.manifest_release(data, "Setup.exe")`, `sdk.available_update({"version": current}, release)`, then `sdk.download(sdk.home_path(), release_url, release)` only after user consent. The download validates expected size and SHA-256; application decides when to run the installer. Manifest: version (numeric x.y.z), size (positive integer bytes), sha256 (64 hexadecimal characters). Old manifests lacking size must be updated by their build pipeline, not bypassed. Never uninstall or overwrite user data as part of updating.

## Language-neutral local protocol

Use the current user's `%LOCALAPPDATA%/Hub`, or `HUB_NOTIFY_ROOT` when launched by Hub. No listening port, server, API key, or administrator permission is needed. Use the same settings and atomic file contract from C#, C++, JS or other Windows runtimes.

* `notifications/<random_uuid_hex>.json`: ID, source (registered program ID), title, message, timestamp (Unix seconds). This local-only text is **not** included in ChatGPT diagnostic reports. Do not add passwords or personal content to notifications.
* `diagnostics-settings.json`: `{"enabled": true}`. Missing file means local collection on, explicit false (or invalid settings) means off. Read it before every event.
* `diagnostics/<random_uuid_hex>.json`: strictly allowlisted object:

```json
{"schema":1,"id":"00000000000000000000000000000001","timestamp":1797782400,"app_id":"iArchive","app_version":"0.13.0","sdk_version":"1.0.0","operation":"update_check","error_type":"ConnectionError","exit_code":null}
```

  ID must be lowercase 32 hex characters, file stem equal to ID. Code must be integer or null. Version may be empty if unknown. Operations and error types must agree with hub_sdk.py allowlists. No raw exception message, traceback, file path, username, computer ID, documents, environment variables, or arbitrary metadata. Write to a unique sibling .tmp file first and atomically rename into .json. On failure, continue the app's original error behavior; do not crash because reporting failed. Hub reads the latest 200 records, and SDK writers retain 200 valid records.

Hub shows local Windows notifications, supports filtering and previews report JSON before copying it to the clipboard. The user can then paste explicitly into ChatGPT. There is no automatic transmission to ChatGPT and no background remote error monitoring. Old applications without SDK can only be monitored for launch errors and nonzero exit codes when Hub starts their process directly; shell shortcuts or processes that launch another process cannot be reliably monitored that way.

## Release quality standard

1. Preserve the user data location and existing formats. Test with isolated fixture data. Validate migrations and recovery; do not silently delete files.
2. Use semantic versioning and a dated human-readable changelog. Keep distinct interface and original art.
3. Run unit tests, especially malformed inputs, cancellation, permission failures, checksum mismatch, and local diagnostic opt-out. Compile/check sources.
4. Build the actual package for the target platform. Run it on the target OS in CI; run through the real startup, core UI and update/rollback behavior when possible. A failure blocks the release.
5. Capture at least two distinct real screenshots of the release; no image-generation substitutes. Run quality_gate.py on the installer, changelog and screenshots. Record file size and SHA-256.
6. Publish only the tested artifact, then update the cloud manifest atomically; never advance it when tests or publishing fail.
7. Record limitations and separate an alpha from a stable release. Commercial code signing is separate from SHA-256.

The Hub and Fluent Desktop pipelines are initial implementations. Other repositories can adopt this standard and the same protocol without changing their UI.
