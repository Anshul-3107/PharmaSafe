# Deploy PharmaSafe to Railway

This guide deploys the Django API. The Android app is built separately. Nothing here copies your development database, gallery, signing key or training datasets to Railway.

| Component | Configuration |
| --- | --- |
| API | One Linux x86-64 CPU container. Python 3.11, Waitress, Django and the three inference engines. |
| Accounts | Railway PostgreSQL over the private network with SSL required. A new service starts with no accounts. |
| Model storage | Private Railway bucket. The server downloads 20 pinned objects totaling 1,023,364,414 bytes on a fresh container. |
| Client | Flutter Android APK and AAB built with the deployed HTTPS URL. |

**Plan for capacity before enabling deployment.** Start testing with one replica, about 4 GB RAM and 2 vCPUs. The local Windows CPU startup test peaked at about 2 GB before live traffic. Check actual Linux peak usage on cold starts and concurrent scans. The [Free and Trial limits](https://docs.railway.com/pricing/plans) are below that measurement. Set usage alerts and a spending limit in Railway. A hard limit may stop the service. Keep one replica because queues, throttles and model state are process-local.

## 1. Check the source and private files

Use the repository root in PowerShell. Keep the local weights you already trained. A GitHub clone alone cannot supply them.

```powershell
Set-Location D:\PharmaSafe
.\.venv\Scripts\python.exe -B backend/railway_assets.py check
```

Expected output is `Verified 20 assets (1,023,364,414 bytes).` This command reads local files only. It checks [the release inventory](../backend/railway_models.json), including MiniLM, the symptom classifier, ConvNeXt V3, the V4 adapter, the V5.2 gate, CLIPSeg, EfficientNetV2-S, YuNet and the ImageNet checkpoint. For a non-default PyTorch cache, set `TORCH_HOME` to the directory containing `hub`. If a check fails, restore the reviewed file from backup. Do not change hashes to accept an unknown checkpoint.

Push the reviewed source and configuration to the branch you intend to deploy. Use the repo root, **not** the `backend` subdirectory. The image needs `ml`, `services`, the registry and the processed label maps. Confirm that the root Dockerfile, .dockerignore, railway.toml and backend/railway_models.json are present on that branch. Never commit secret values, bucket credentials or local model binaries.

If Docker is available you can run `docker build -t pharmasafe-check .` locally. The build installs the pinned CPU dependencies. Alternatively, once [Railway image and database check](../.github/workflows/railway-check.yml) is on your GitHub default branch, run it manually under Actions on the chosen revision. It builds the image and checks migrations against disposable TLS PostgreSQL without Railway credentials. With no models that check expects readiness to return 503.

## 2. Create the private services

1. Create an empty Railway project. Choose a region near your users. Use a separate staging environment for tests.
2. Add [PostgreSQL](https://docs.railway.com/databases/postgresql) named `Postgres`. Keep its persistent storage. Use the private `DATABASE_URL` with a host ending in `.railway.internal`. The app rejects public URLs, custom query parameters and SQLite fallback in Railway mode. Keep the database private and configure backups before storing account data.
3. Add a [private bucket](https://docs.railway.com/storage-buckets) named `models`. Use its Credentials tab to add **read-only credentials** for the API. Keep the original read/write credentials only for the upload. Note the endpoint, region, S3 bucket name and addressing style. The S3 name includes a suffix.

## 3. Upload the reviewed weights once

Use a separate temporary Python environment so the upload SDK does not modify the ML environment. Run these commands yourself. The upload writes only the approved objects into the selected bucket. It never deletes objects.

```powershell
$uploader = Join-Path $env:LOCALAPPDATA 'PharmaSafe\railway-uploader'
py -3.11 -m venv $uploader
$python = Join-Path $uploader 'Scripts\python.exe'
& $python -m pip install -r backend/requirements-bucket.txt
if ($LASTEXITCODE) { throw 'Uploader installation failed' }
& $python backend/railway_assets.py upload
```

Use a fresh terminal without existing `MODEL_*` variables. At the prompts enter the bucket HTTPS endpoint, region, **write** access key ID, write secret and S3 bucket name. The credential prompts hide the input. Use the exact values from Railway. For a legacy path-style bucket set `$env:MODEL_ADDRESSING_STYLE='path'` first and use `path` on the service too.

The upload uses content-addressed keys under `pharmasafe/sha256/`. Repeating the upload with the same files writes the same keys. Keep those objects for future restarts and rollbacks. Each fresh API instance streams the objects to temporary files, verifies their sizes and SHA-256 digests and then moves them into place. The inference services also enforce their own model pins. No training or external model-hub fetch runs during boot.

## 4. Configure the API before starting it

1. Add an empty service named `api`. Under Networking generate a Railway HTTP domain. Use the same target port as the service's `PORT`. Railway normally injects it. If you must choose a port explicitly, set both to `8080`. Leave raw TCP forwarding off.
2. Copy [backend/.env.railway.example](../backend/.env.railway.example) into the **API service** Variables raw editor. Replace references with the Railway variable picker if your service names differ. Confirm `PHARMASAFE_ALLOWED_HOSTS` resolves to your exact hostname without a scheme or path. You may supply the literal generated hostname. Use only the read-only bucket key pair.
3. Generate a new secret once in a private terminal and store it as `PHARMASAFE_SECRET_KEY` in Railway. Keep the same value across deployments. Never paste the output into chat, GitHub, screenshots or the app.

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

4. Leave `PHARMASAFE_API_KEY` unset. The Android client authenticates individual users. Keep CORS empty. Keep `PHARMASAFE_BEHIND_PROXY=false` because Waitress consumes the HTTPS scheme header. Use only [Railway's HTTP edge](https://docs.railway.com/networking/public-networking/specs-and-limits) with this entry point. Other proxies or untrusted peers on the private network change the trust boundary. The app ignores forwarded IP chains and uses Railway's validated X-Real-IP value for anonymous throttles.
5. Connect the service to your GitHub repo and select the branch containing these changes. Keep the root directory at the repository root. Inspect the detected [railway.toml](../railway.toml) settings. Remove conflicting dashboard overrides. Disable automatic deploys if you want each deployment to be manual. Restrict access to the project and its secrets.
6. Deploy. The [pre-deploy command](https://docs.railway.com/deployments/pre-deploy-command) applies migrations. The serving process checks production settings and unapplied migrations, verifies the model inventory and loads all engines before binding to `0.0.0.0:$PORT`. The [readiness check](https://docs.railway.com/deployments/healthchecks) has a 600-second startup budget. The original Windows/Caddy setup still uses `backend/serve.py`.

## 5. Verify before building Android

Replace the sample hostname with the one Railway generated.

```powershell
$domain = 'your-service.up.railway.app'
$api = & .\scripts\railway_check.ps1 -RailwayDomain $domain
Invoke-RestMethod "$api/ready/"
Invoke-RestMethod "$api/health/"
```

| Route | Expected behavior |
| --- | --- |
| GET /api/v1/ready/ | 200 and `ready` when all three engines are loaded and the database responds. Otherwise 503 if the server is accepting requests. |
| GET /api/v1/health/ | 200, service `pharmasafe-api`, versions V4 / V5.2 / V1. This route alone does not prove model readiness. |
| GET /api/v1/mode1/catalog/ | 401 without authentication. |
| POST /api/v1/auth/register/ | 201 for a new test user. Use the app to avoid putting credentials in shell history. |

Use synthetic or consented test inputs. Test sign-in, each assessment, unrelated-photo rejection, heatmaps and account deletion. Restart the service once and verify that a test account survives and models reload. Check response times, memory, rate limits, redacted logs and Railway costs. The readiness probe runs during rollout. For ongoing checks use an external monitor on `/api/v1/ready/`. The existing GitHub availability workflow checks the separate health route when the repository variable `PHARMASAFE_DOMAIN` is set.

## 6. Build the signed Android client

Use the original Windows account with the protected upload key. The following command checks the HTTPS service, readiness and versions before passing the public API URL to Flutter. It uses cached Android dependencies by default.

```powershell
powershell.exe -NoProfile -File scripts/android_release.ps1 -RailwayDomain $domain
```

If Gradle reports missing cached dependencies, add `-ResolveDependencies` when you choose to fetch them. For your own custom domain, verify both endpoints manually and use `-ApiUrl https://your-host/api/v1`. Never include database or bucket credentials in a build. A `-Preview` build remains disconnected.

- Test APK — `flutter_app/build/app/outputs/flutter-apk/app-release.apk`
- Verified bundle — `flutter_app/build/app/outputs/bundle/release/pharmasafe-verified.aab`

Test the release on a phone using mobile data with the USB cable disconnected. For a local Flutter debug session against the deployed service, run the following from the same PowerShell session.

```powershell
Set-Location flutter_app
flutter run --no-pub --dart-define="PHARMASAFE_API_URL=https://$domain/api/v1"
```

## Recovery

- **Build failure** — Check the root directory, CPU wheel URLs and Linux x86-64 build logs. Never use the local Windows virtual environment in the image.
- **Migration failure** — Verify the private PostgreSQL reference and TLS support. Back up the database before schema changes. Avoid blindly reversing migrations.
- **Provisioning failure** — Verify read-only keys, endpoint, region, addressing style and the exact object keys. Restore missing objects with the uploader. Avoid printing credentials or disabling integrity checks.
- **502 or timeout** — Confirm the public target port, memory limit and startup logs. A missing verified asset stops startup. A cold restart may require the full download again.
- **Rollback** — Redeploy the last known good compatible revision with its matching object inventory. Confirm schema compatibility before changing revisions. The current inventory intentionally excludes old experimental weights.

The service remains an educational prototype. Public availability does not establish clinical validity. Review model and dataset licences, privacy obligations and clinical safety before opening it to public health use.
