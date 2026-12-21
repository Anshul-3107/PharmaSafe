import { configuration } from '../lib/health.mjs';

// Public configuration check only. Only the scheduler contacts Django.
export default function status(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  return res.status(200).json({ configured: Boolean(configuration(process.env)) });
}
