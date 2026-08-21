import 'dotenv/config';
import bcrypt from 'bcryptjs';
import cors from 'cors';
import express, { type Request, type Response } from 'express';
import rateLimit from 'express-rate-limit';
import helmet from 'helmet';
import jwt, { type SignOptions } from 'jsonwebtoken';
import swaggerUi from 'swagger-ui-express';
import { z } from 'zod';
import { pool, query } from './db.js';
import { idwEstimate } from './science.js';

const app = express();
const port = Number(process.env.API_PORT ?? 4000);
const jwtSecret = process.env.JWT_SECRET ?? 'development-secret-change-me';

app.set('trust proxy', 1);
app.use(helmet());
app.use(cors({ origin: process.env.FRONTEND_ORIGIN?.split(',') ?? true }));
app.use(express.json({ limit: '1mb' }));
app.use(rateLimit({ windowMs: 60_000, limit: 120, standardHeaders: true, legacyHeaders: false }));

const openApi = {
  openapi: '3.0.3',
  info: { title: 'ClimaSense API', version: '0.1.0', description: 'API de inteligencia climática para Guatemala' },
  servers: [{ url: '/api' }],
  paths: {
    '/health': { get: { responses: { '200': { description: 'Servicio disponible' } } } },
    '/overview': { get: { responses: { '200': { description: 'Resumen climático por zona' } } } },
    '/zones': { get: { responses: { '200': { description: 'Zonas disponibles' } } } },
    '/alerts': { get: { responses: { '200': { description: 'Alertas recientes' } } } },
    '/data-quality': { get: { responses: { '200': { description: 'Estado de fuentes y calidad de observaciones' } } } },
    '/zones/{department}/interpolated': { get: { responses: { '200': { description: 'Estimación espacial IDW' } } } },
  },
};

function signUser(user: { id: string; email: string; role: string }) {
  const options: SignOptions = { expiresIn: (process.env.JWT_EXPIRES_IN ?? '8h') as SignOptions['expiresIn'] };
  return jwt.sign(user, jwtSecret, options);
}

async function bootstrapAdmin() {
  const email = process.env.ADMIN_EMAIL ?? 'admin@climasense.local';
  const password = process.env.ADMIN_PASSWORD ?? 'climasense-admin';
  const passwordHash = await bcrypt.hash(password, 12);
  await query(
    `INSERT INTO users (email, password_hash, full_name, role)
     VALUES ($1, $2, 'Administrador ClimaSense', 'system_admin')
     ON CONFLICT (email) DO NOTHING`,
    [email, passwordHash],
  );
}

app.get('/api/health', async (_req, res) => {
  try {
    await query('SELECT 1');
    res.json({ status: 'ok', service: 'api', timestamp: new Date().toISOString() });
  } catch (error) {
    res.status(503).json({ status: 'error', service: 'api', error: String(error) });
  }
});

app.get('/api/overview', async (_req, res) => {
  const result = await query(`
    WITH latest_observation AS (
      SELECT DISTINCT ON (s.zone_id) o.*, s.zone_id
      FROM observations o JOIN stations s ON s.id = o.station_id
      ORDER BY s.zone_id, o.observed_at DESC,
        CASE s.source
          WHEN 'open-meteo' THEN 0
          WHEN 'openweather' THEN 1
          WHEN 'nasa-power' THEN 2
          WHEN 'open-meteo-archive' THEN 3
          ELSE 9
        END,
        s.source
    ), latest_prediction AS (
      SELECT DISTINCT ON (p.zone_id, p.horizon_hours) p.*
      FROM predictions p
      ORDER BY p.zone_id, p.horizon_hours, p.issued_at DESC
    ), latest_alert AS (
      SELECT DISTINCT ON (a.zone_id) a.*
      FROM alerts a
      WHERE a.valid_until >= now()
      ORDER BY a.zone_id, a.created_at DESC
    )
    SELECT z.id, z.name, z.department, z.center_lat, z.center_lon,
      json_build_object(
        'observedAt', lo.observed_at,
        'temperatureC', lo.temperature_c,
        'precipitationMm', lo.precipitation_mm,
        'humidityPct', lo.humidity_pct,
        'windKmh', lo.wind_kmh,
        'pressureHpa', lo.pressure_hpa,
        'cloudPct', lo.cloud_pct,
        'uvIndex', lo.uv_index
      ) AS current,
      COALESCE(json_agg(json_build_object(
        'horizonHours', lp.horizon_hours,
        'validAt', lp.valid_at,
        'temperatureC', lp.temperature_c,
        'precipitationMm', lp.precipitation_mm,
        'humidityPct', lp.humidity_pct,
        'windKmh', lp.wind_kmh,
        'pressureHpa', lp.pressure_hpa,
        'cloudPct', lp.cloud_pct,
        'uvIndex', lp.uv_index,
        'modelVersion', lp.model_version
      ) ORDER BY lp.horizon_hours) FILTER (WHERE lp.zone_id IS NOT NULL), '[]') AS predictions,
      CASE WHEN la.id IS NULL THEN NULL ELSE json_build_object(
        'id', la.id, 'level', la.level, 'score', la.score, 'title', la.title,
        'message', la.message, 'validUntil', la.valid_until
      ) END AS alert
    FROM zones z
    LEFT JOIN latest_observation lo ON lo.zone_id = z.id
    LEFT JOIN latest_prediction lp ON lp.zone_id = z.id
    LEFT JOIN latest_alert la ON la.zone_id = z.id
    GROUP BY z.id, lo.observed_at, lo.temperature_c, lo.precipitation_mm, lo.humidity_pct,
      lo.wind_kmh, lo.pressure_hpa, lo.cloud_pct, lo.uv_index, la.id, la.level, la.score,
      la.title, la.message, la.valid_until
    ORDER BY z.name`,
  );
  res.json({ generatedAt: new Date().toISOString(), zones: result.rows });
});

app.get('/api/zones', async (_req, res) => {
  const result = await query(`
    SELECT id, name, department, center_lat AS "centerLat", center_lon AS "centerLon",
      ST_AsGeoJSON(boundary)::json AS boundary
    FROM zones ORDER BY name`);
  res.json(result.rows);
});

app.get('/api/zones/:department/predictions', async (req, res) => {
  const result = await query(`
    SELECT p.issued_at AS "issuedAt", p.valid_at AS "validAt", p.horizon_hours AS "horizonHours",
      p.temperature_c AS "temperatureC", p.precipitation_mm AS "precipitationMm",
      p.humidity_pct AS "humidityPct", p.wind_kmh AS "windKmh", p.pressure_hpa AS "pressureHpa",
      p.cloud_pct AS "cloudPct", p.uv_index AS "uvIndex", p.confidence_low AS "confidenceLow",
      p.confidence_high AS "confidenceHigh", p.model_version AS "modelVersion"
    FROM predictions p JOIN zones z ON z.id = p.zone_id
    WHERE z.department = $1 AND p.valid_at >= now() - interval '1 hour'
    ORDER BY p.valid_at`, [req.params.department]);
  res.json(result.rows);
});

app.get('/api/alerts', async (req, res) => {
  const limit = Math.min(Number(req.query.limit ?? 50), 100);
  const result = await query(`
    SELECT a.id, z.department, z.name AS zone, a.level, a.score, a.title, a.message,
      a.valid_from AS "validFrom", a.valid_until AS "validUntil", a.created_at AS "createdAt"
    FROM alerts a JOIN zones z ON z.id = a.zone_id
    ORDER BY a.created_at DESC LIMIT $1`, [limit]);
  res.json(result.rows);
});

app.get('/api/metrics', async (_req, res) => {
  const result = await query(`
    SELECT z.department, COUNT(p.*)::int AS prediction_count,
      MAX(p.issued_at) AS last_prediction, MAX(p.model_version) AS model_version
    FROM zones z LEFT JOIN predictions p ON p.zone_id = z.id
    GROUP BY z.department ORDER BY z.department`);
  res.json({ metrics: result.rows });
});

app.get('/api/data-quality', async (_req, res) => {
  const [sources, quality] = await Promise.all([
    query(`SELECT source, last_success_at AS "lastSuccessAt", last_error AS "lastError",
      records_total AS "recordsTotal", updated_at AS "updatedAt"
      FROM source_status ORDER BY source`),
    query(`SELECT s.source, o.quality_status AS "qualityStatus", COUNT(*)::int AS count
      FROM observations o JOIN stations s ON s.id = o.station_id
      GROUP BY s.source, o.quality_status ORDER BY s.source, o.quality_status`),
  ]);
  res.json({ sources: sources.rows, observations: quality.rows });
});

const interpolatedVariables = new Set([
  'temperature_c', 'precipitation_mm', 'humidity_pct', 'wind_kmh',
  'pressure_hpa', 'cloud_pct', 'uv_index',
]);

app.get('/api/zones/:department/interpolated', async (req, res) => {
  const variable = String(req.query.variable ?? 'temperature_c');
  const latitude = Number(req.query.lat);
  const longitude = Number(req.query.lon);
  const power = Number(req.query.power ?? 2);
  if (!interpolatedVariables.has(variable) || !Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    return res.status(400).json({ error: 'variable, lat y lon válidos son requeridos' });
  }
  if (latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180 || power <= 0 || power > 10) {
    return res.status(400).json({ error: 'coordenadas o potencia IDW fuera de rango' });
  }
  const result = await query<{ latitude: number; longitude: number; value: number }>(`
    SELECT ST_Y(s.location::geometry) AS latitude, ST_X(s.location::geometry) AS longitude,
      latest.value
    FROM stations s
    JOIN zones z ON z.id = s.zone_id
    JOIN LATERAL (
      SELECT o.${variable} AS value
      FROM observations o
      WHERE o.station_id = s.id AND o.quality_status <> 'rejected'
      ORDER BY o.observed_at DESC LIMIT 1
    ) latest ON latest.value IS NOT NULL
    WHERE z.department = $1`, [req.params.department]);
  const points = result.rows.map((row) => ({ latitude: Number(row.latitude), longitude: Number(row.longitude), value: Number(row.value) }));
  return res.json({ department: req.params.department, variable, latitude, longitude, power, ...idwEstimate(points, latitude, longitude) });
});

const loginSchema = z.object({ email: z.string().email(), password: z.string().min(8) });
app.post('/api/auth/login', async (req, res) => {
  const parsed = loginSchema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: 'Correo y contraseña válidos son requeridos' });
  const result = await query<{ id: string; email: string; password_hash: string; role: string }>(
    'SELECT id, email, password_hash, role FROM users WHERE email = $1 AND is_active = true',
    [parsed.data.email],
  );
  const user = result.rows[0];
  if (!user || !(await bcrypt.compare(parsed.data.password, user.password_hash))) {
    return res.status(401).json({ error: 'Credenciales inválidas' });
  }
  return res.json({ token: signUser({ id: user.id, email: user.email, role: user.role }) });
});

app.use('/api/docs', swaggerUi.serve, swaggerUi.setup(openApi));

app.use((error: unknown, _req: Request, res: Response, _next: unknown) => {
  console.error(error);
  res.status(500).json({ error: 'Error interno del servidor' });
});

async function main() {
  await query('SELECT 1');
  await bootstrapAdmin();
  app.listen(port, () => console.log(`ClimaSense API listening on :${port}`));
}

main().catch((error) => {
  console.error('Unable to start API', error);
  process.exit(1);
});
