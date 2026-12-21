import assert from 'node:assert/strict';
import test from 'node:test';
import heartbeat from '../api/heartbeat.mjs';
import status from '../api/status.mjs';
import { configuration, probe } from '../lib/health.mjs';

const secret = 'x'.repeat(40);
const url = 'https://backend.example/api/v1';
const response = () => ({
  setHeader() {},
  status(code) { this.code = code; return this; },
  json(body) { return { code: this.code, body }; },
});

test('only accepts configured HTTPS origins or API roots', () => {
  for (const target of ['http://example.com', 'https://u:p@example.com', url + '?user=x', url + '/auth']) {
    assert.equal(configuration({ CRON_SECRET: secret, PHARMASAFE_API_URL: target }), null);
  }
  assert.equal(configuration({ CRON_SECRET: 'weak', PHARMASAFE_API_URL: url }), null);
});

test('only authorized GET probes the fixed health URL once', async t => {
  const old = { ...process.env };
  t.after(() => {
    for (const key of ['PHARMASAFE_API_URL', 'CRON_SECRET']) {
      if (old[key] === undefined) delete process.env[key];
      else process.env[key] = old[key];
    }
  });
  const fetch = t.mock.method(globalThis, 'fetch', async (target, options) => {
    assert.equal(target.href, url + '/health/');
    assert.equal(options.redirect, 'error');
    assert.equal(JSON.stringify(options.headers).includes(secret), false);
    return Response.json({ status: 'ok', service: 'pharmasafe-api', private: 'discard' });
  });
  const call = (token, method = 'GET') => heartbeat({
    method, headers: { authorization: token }, query: { url: 'https://other.example' },
  }, response());
  delete process.env.CRON_SECRET;
  assert.equal((await call()).code, 503);
  process.env.CRON_SECRET = secret;
  process.env.PHARMASAFE_API_URL = url;
  assert.deepEqual(status({}, response()).body, { configured: true });
  assert.equal((await call()).code, 401);
  assert.equal((await call('Bearer ' + 'y'.repeat(40))).code, 401);
  assert.equal((await call('Bearer ' + secret, 'POST')).code, 405);
  assert.equal(fetch.mock.callCount(), 0);
  const result = await call('Bearer ' + secret);
  assert.equal(result.code, 200);
  assert.equal(result.body.status, 'ok');
  assert.equal(result.body.private, undefined);
  assert.equal(fetch.mock.callCount(), 1);
});

test('rejects failed, malformed and unrelated responses and reports timeouts', async () => {
  for (const result of [new Response(null, { status: 503 }), new Response('bad'), Response.json({ status: 'ok' })]) {
    assert.equal((await probe(url, async () => result))[0], 502);
  }
  assert.equal((await probe(url, async () => { throw new DOMException('', 'TimeoutError'); }))[0], 504);
});
