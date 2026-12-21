# PharmaSafe on a dedicated Windows host

For Railway, use the [Railway deployment guide](../docs/railway.md) and the repository-root Dockerfile. The Windows commands below assume a local Caddy proxy.

Run one Waitress process behind one same-host Caddy proxy. Use a dedicated host without untrusted local users. Waitress trusts one loopback hop for client IP and scheme. Do not put another proxy in front without reviewing that trust boundary and quota attribution. Keep USB development on a separate machine.

## Provision

1. Use separate non-administrator service identities and a persistent Caddy data directory protected by Windows ACLs. Keep code, verified model files, and executables read-only for the services. Protect SQLite, its journal directory, temporary files and backups with restricted permissions and volume encryption. Start with a fresh production copy without the developer database. Back up existing production data before migrations.
2. Follow the Python environment setup in the root README, choosing the CPU or CUDA wheel pair for the host. Use the project virtual environment's Python executable for the service and all commands below. Run `python scripts/security_audit.py --installed` from the repository root before deployment. Install a verified Caddy binary in an administrator-controlled directory. Tested with Caddy 2.11.9.
3. Point a dedicated DNS hostname at this server. Ensure any published IPv6 record works. Set PHARMASAFE_DOMAIN for Caddy and PHARMASAFE_ALLOWED_HOSTS for Django to that exact hostname without scheme or path. Set PHARMASAFE_ENV=production and a persistent random PHARMASAFE_SECRET_KEY in the backend service environment using a secret manager. Generate once with `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Keep PHARMASAFE_BEHIND_PROXY=false for serve.py. Leave CORS empty for the native app. Never bundle server secrets in Flutter.
4. Keep inbound traffic denied by default on the host and perimeter. Allow public TCP 80 and 443 only for Caddy. Restrict remote administration to a private management network. Never forward 8000, 8081, database or management ports. Review existing broad allow rules. Preview the app-specific rule with `./firewall.ps1 -CaddyPath C:\Caddy\caddy.exe -WhatIf`. Apply from elevated PowerShell on the intended host by omitting -WhatIf. Roll back with `Remove-NetFirewallRule -Name PharmaSafe-Caddy-Web`. The script leaves other rules and default policy untouched.

## Start and verify

Provision the [YuNet asset](../README.md) for Skincare Studio alongside the other verified model files. From the repository root, run `python -c "from services.face_gate import FaceGate; FaceGate()"` under the service account to verify the local detector. A healthy API response alone does not load this model.

Run in backend with the above environment. Configure the service manager to start each process at boot, restart on failure with backoff, and use this working directory.

```powershell
python manage.py check --deploy --fail-level WARNING
python manage.py migrate --noinput
python serve.py
```

In the proxy service environment validate and start Caddy after the backend is ready.

```powershell
caddy validate --config Caddyfile
caddy run --config Caddyfile
```

Caddy handles certificate issuance, renewal and HTTP redirects. Only send real requests over HTTPS. The proxy exposes only /api/v1/, limits bodies to 13 MiB and omits detailed request error logs for privacy. Restart after configuration changes because the admin API is disabled. Verify the public certificate with `curl.exe -i "https://$env:PHARMASAFE_DOMAIN/api/v1/health/"`. Expect 200 with HSTS and no-store. Confirm /admin/ returns 404 and /api/v1/mode1/catalog/ returns 401 when signed out. Confirm the backend listener is 127.0.0.1 only. Keep a single process because queues and quotas are process-local.

## Android release

Set PHARMASAFE_STORE_FILE to the absolute path of the private release keystore. Supply PHARMASAFE_STORE_PASSWORD, PHARMASAFE_KEY_ALIAS and PHARMASAFE_KEY_PASSWORD through the build environment. Keep the signing key backed up separately. From flutter_app build with the actual DNS hostname set in PHARMASAFE_DOMAIN.

```powershell
flutter build appbundle --release --dart-define=PHARMASAFE_API_URL=https://$env:PHARMASAFE_DOMAIN/api/v1
```

Debug builds retain local USB access. Release builds require HTTPS. Verify authentication and all scan flows against the intended host before distribution.

### Windows upload key and signed previews

Use the same Windows account and computer that created the upload key. The signing helper reads the PKCS12 keystore and DPAPI-encrypted password from `%LOCALAPPDATA%\PharmaSafe\Signing`. Keep a separate protected backup of the key and recoverable password before publication. Copying the encrypted password file alone to another machine will not restore it.

Run from the repository root. Preview builds have no backend and cannot sign in. Only supply an API URL after the service is live. The helper uses cached Gradle 9.5.0 and runs offline unless you explicitly add `-ResolveDependencies`.

```powershell
powershell.exe -NoProfile -File scripts/android_release.ps1 -Preview
powershell.exe -NoProfile -File scripts/android_release.ps1 -ApiUrl https://your-host.example/api/v1
```

The helper outputs `flutter_app/build/app/outputs/flutter-apk/app-release.apk` and `flutter_app/build/app/outputs/bundle/release/pharmasafe-verified.aab`. It preserves the original Gradle AAB and checks the manifest-first copy against every original entry and the upload certificate.

The production defaults are V4, V5.2 and V1 for symptoms, skin scans and skincare. The raw registry lists base models. Verify the effective versions at the health endpoint. Confirm dataset usage rights and review service logging, retention, backups and the public privacy policy before accepting real users.
