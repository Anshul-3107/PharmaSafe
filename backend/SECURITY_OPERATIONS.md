# PharmaSafe security checks

Run from the repository root with the application Python environment. The scanner requires PyYAML and packaging. It sends public package names and versions to OSV. It never reads application records.

```powershell
python scripts/security_audit.py --installed
python backend/manage.py test triage
Set-Location flutter_app
flutter pub get --enforce-lockfile
flutter analyze --no-pub
flutter test --no-pub
```

The scanner exits unsuccessfully on advisory matches, inventory drift or lookup failures. Review each ID at https://osv.dev and group aliases before counting distinct issues. Record affected features, fixed versions and test results. Prioritize exposed web and image processing dependencies. Validate CUDA and model compatibility in a separate environment before changing PyTorch. Re-run tests and the scan after updates.

Use `python scripts/security_audit.py --refresh` after changing the Python environment. Review and commit the refreshed runtime-versions.txt with dependency changes. Update the root package list in the scanner for new Python imports. This inventory covers the current platform's runtime dependencies, strips local wheel suffixes and is used as constraints for CI. Hosted Pub versions come from pubspec.lock. Native Gradle, operating system, CUDA driver and proxy packages require separate review. advisories.txt is the initial scan snapshot from 14 December 2026.

## Automated checks

Publish the workflows with the application source, runtime inventory, model manifest and integrity pins. Keep credentials, patient data, datasets and model binaries out of Git. Enable GitHub Actions and failure notifications. Security runs on pushes, pull requests, manual dispatch and daily at 02:23 UTC. The hosted backend suite avoids trained weights. Run the full suite locally before deployment.

After deployment set the repository variable PHARMASAFE_DOMAIN to the public API hostname. Run PharmaSafe availability manually and confirm delivery of workflow failure notifications. The scheduled check runs approximately every 15 minutes on the default branch and skips when the hostname is unset. It checks TLS, HSTS, no-store and service identity. Model inference and database availability are outside this probe.

## Runtime alerts

Capture backend stderr through the service manager. Route warnings containing security_alert to the operator's alert channel. Each process tracks a rolling minute and limits each category to one alert every five minutes. Counters reset at restart.

| Category | Threshold | First check |
|---|---:|---|
| login_rejected | 8 | Check for login failures after app changes or repeated invalid attempts |
| access_denied | 20 | Check session expiry and access rules |
| throttled | 5 | Review quotas and traffic |
| service_failure | 3 | Check queue saturation, model integrity and timeouts |
| internal_error | 1 | Check backend health and recent deployments |

These are service-wide signals. Avoid inferring individual user behavior from them. Keep request data and credentials out of incident reports.
