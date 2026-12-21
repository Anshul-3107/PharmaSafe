import { authorized, configuration, probe } from '../lib/health.mjs';

export default async function heartbeat(req, res) {
  res.setHeader('Cache-Control', 'private, no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json({ status: 'method_not_allowed' });
  }
  const config = configuration(process.env);
  if (!config) return res.status(503).json({ status: 'unconfigured' });
  if (!authorized(req.headers.authorization, config.secret)) {
    return res.status(401).json({ status: 'unauthorized' });
  }
  const [code, status] = await probe(config.url);
  return res.status(code).json({ status, checkedAt: new Date().toISOString() });
}
