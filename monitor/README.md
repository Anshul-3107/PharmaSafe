# PharmaSafe heartbeat

This standalone Vercel project makes a single GET request to the PharmaSafe health route per authenticated invocation. The public page reports configuration only. The browser can stay closed. No model files, user credentials or database are required.

## Free setup

1. Deploy the Django API first. Confirm that its public HTTPS `/api/v1/health/` returns JSON containing `"service":"pharmasafe-api"` and `"status":"ok"`. Check your provider's usage rules and budget before scheduling requests.
2. Import the repository in Vercel. Choose the branch containing this directory as the production branch. Set **Root Directory** to `monitor` and **Framework Preset** to **Other**. Leave the build command empty. Static files are in `public`.
3. Add two **Production** environment variables, then deploy. Set `PHARMASAFE_API_URL` to your backend origin or API root, such as `https://your-service.example/api/v1`. Set `CRON_SECRET` to a dedicated random secret. Generate one privately with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Never use a Django secret, user token or API key.
4. In [cron-job.org](https://console.cron-job.org/), create one job for `https://YOUR-VERCEL-DOMAIN/api/heartbeat`. Use GET every five minutes (`*/5 * * * *`) with a timeout of at least 20 seconds. Add the custom header `Authorization` with value `Bearer YOUR_CRON_SECRET`. Replace the placeholder with the same secret. Keep it out of the URL. Use the final production hostname with no redirects. Enable failure alerts.
5. Run the scheduler's test. Expect HTTP 200 and a fresh `checkedAt`. Confirm a second success five minutes later in execution history. A 401 indicates authentication failure, 503 missing configuration, 502 an unreachable or unexpected response and 504 a 15-second backend timeout. An asleep backend may need longer to start.

The scheduler makes 288 requests per day. A successful check confirms the API responded. It does not confirm all models are loaded. Pauses, quotas, restarts or provider sleep policies can interrupt service. Disable the job when you stop using the deployment. To rotate the secret, redeploy with a new value and update the scheduler header.

## Optional Vercel Pro schedule

Disable the external job first. On a paid plan supporting five-minute schedules, add the following top-level property to `vercel.json` and redeploy to production. Vercel sends the configured bearer token automatically. Leave this property out on Hobby.

```json
"crons": [{ "path": "/api/heartbeat", "schedule": "*/5 * * * *" }]
```

## Tests

From this directory, run `node --test test/heartbeat.test.mjs` with Node 22 or later. No packages are required.
