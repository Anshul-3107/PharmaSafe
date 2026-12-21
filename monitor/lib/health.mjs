import { timingSafeEqual } from 'node:crypto';

export function configuration(env) {
  const secret = env.CRON_SECRET ?? '';
  if (!/^[A-Za-z0-9_-]{32,256}$/.test(secret)) return null;
  try {
    const url = new URL(env.PHARMASAFE_API_URL);
    if (url.protocol !== 'https:' || url.username || url.password || url.port ||
        url.search || url.hash || !/^\/(api\/v1\/?)?$/.test(url.pathname)) return null;
    url.pathname = '/api/v1/health/';
    return { url, secret };
  } catch {
    return null;
  }
}

export function authorized(header, secret) {
  if (typeof header !== 'string') return false;
  const actual = Buffer.from(header);
  const expected = Buffer.from('Bearer ' + secret);
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

export async function probe(url, request = fetch) {
  const start = Date.now();
  try {
    const response = await request(url, {
      method: 'GET',
      headers: { Accept: 'application/json', 'Cache-Control': 'no-cache' },
      redirect: 'error',
      cache: 'no-store',
      signal: AbortSignal.timeout(15000),
    });
    if (response.status !== 200) return [502, 'upstream_error'];
    const data = await response.json();
    if (data?.status !== 'ok' || data.service !== 'pharmasafe-api') {
      return [502, 'unexpected_response'];
    }
    return [200, 'ok'];
  } catch (error) {
    return error?.name === 'TimeoutError' ? [504, 'timeout'] : [502, 'unreachable'];
  } finally {
    console.info('health_check_ms', Date.now() - start);
  }
}
