CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TYPE user_role AS ENUM ('citizen', 'farmer', 'institutional_admin', 'system_admin');
CREATE TYPE alert_level AS ENUM ('green', 'yellow', 'orange', 'red');

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  full_name TEXT NOT NULL,
  role user_role NOT NULL DEFAULT 'citizen',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS zones (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  department TEXT NOT NULL UNIQUE,
  center_lat DOUBLE PRECISION NOT NULL,
  center_lon DOUBLE PRECISION NOT NULL,
  boundary GEOGRAPHY(POLYGON, 4326),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS stations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source TEXT NOT NULL,
  external_id TEXT NOT NULL,
  zone_id UUID REFERENCES zones(id) ON DELETE SET NULL,
  location GEOGRAPHY(POINT, 4326) NOT NULL,
  elevation_m DOUBLE PRECISION,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(source, external_id)
);

CREATE TABLE IF NOT EXISTS observations (
  observed_at TIMESTAMPTZ NOT NULL,
  station_id UUID NOT NULL REFERENCES stations(id) ON DELETE CASCADE,
  temperature_c DOUBLE PRECISION,
  precipitation_mm DOUBLE PRECISION,
  humidity_pct DOUBLE PRECISION,
  wind_kmh DOUBLE PRECISION,
  pressure_hpa DOUBLE PRECISION,
  cloud_pct DOUBLE PRECISION,
  uv_index DOUBLE PRECISION,
  source_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  quality_status TEXT NOT NULL DEFAULT 'valid' CHECK (quality_status IN ('valid', 'flagged', 'rejected')),
  quality_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_training_eligible BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (observed_at, station_id)
);
SELECT create_hypertable('observations', by_range('observed_at'), if_not_exists => TRUE);

CREATE TABLE IF NOT EXISTS predictions (
  issued_at TIMESTAMPTZ NOT NULL,
  valid_at TIMESTAMPTZ NOT NULL,
  zone_id UUID NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
  horizon_hours INTEGER NOT NULL CHECK (horizon_hours IN (1, 6, 12, 24, 48, 72)),
  temperature_c DOUBLE PRECISION,
  precipitation_mm DOUBLE PRECISION,
  humidity_pct DOUBLE PRECISION,
  wind_kmh DOUBLE PRECISION,
  pressure_hpa DOUBLE PRECISION,
  cloud_pct DOUBLE PRECISION,
  uv_index DOUBLE PRECISION,
  confidence_low JSONB NOT NULL DEFAULT '{}'::jsonb,
  confidence_high JSONB NOT NULL DEFAULT '{}'::jsonb,
  model_version TEXT NOT NULL DEFAULT 'baseline-persistence',
  PRIMARY KEY (issued_at, zone_id, horizon_hours)
);
SELECT create_hypertable('predictions', by_range('issued_at'), if_not_exists => TRUE);

CREATE TABLE IF NOT EXISTS alert_config (
  zone_id UUID PRIMARY KEY REFERENCES zones(id) ON DELETE CASCADE,
  alpha_p DOUBLE PRECISION NOT NULL DEFAULT 0.40 CHECK (alpha_p >= 0),
  alpha_v DOUBLE PRECISION NOT NULL DEFAULT 0.25 CHECK (alpha_v >= 0),
  alpha_h DOUBLE PRECISION NOT NULL DEFAULT 0.20 CHECK (alpha_h >= 0),
  alpha_t DOUBLE PRECISION NOT NULL DEFAULT 0.15 CHECK (alpha_t >= 0),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (alpha_p + alpha_v + alpha_h + alpha_t = 1.0)
);

CREATE TABLE IF NOT EXISTS alerts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  zone_id UUID NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
  level alert_level NOT NULL,
  score DOUBLE PRECISION NOT NULL CHECK (score >= 0 AND score <= 1),
  title TEXT NOT NULL,
  message TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  valid_until TIMESTAMPTZ NOT NULL,
  dedupe_key TEXT NOT NULL,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(dedupe_key)
);

CREATE TABLE IF NOT EXISTS subscriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,
  zone_id UUID NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
  alert_types TEXT[] NOT NULL DEFAULT ARRAY['yellow','orange','red'],
  endpoint TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS source_status (
  source TEXT PRIMARY KEY,
  last_success_at TIMESTAMPTZ,
  last_error TEXT,
  records_total BIGINT NOT NULL DEFAULT 0,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS risk_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  zone_id UUID NOT NULL REFERENCES zones(id) ON DELETE CASCADE,
  occurred_at TIMESTAMPTZ NOT NULL,
  event_type TEXT NOT NULL,
  severity alert_level NOT NULL DEFAULT 'orange',
  confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  source TEXT NOT NULL,
  precipitation_mm DOUBLE PRECISION,
  wind_kmh DOUBLE PRECISION,
  temperature_c DOUBLE PRECISION,
  notes TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE alert_config ADD COLUMN IF NOT EXISTS calibration_version TEXT NOT NULL DEFAULT 'manual-linear-v1';
ALTER TABLE alert_config ADD COLUMN IF NOT EXISTS calibration_samples INTEGER NOT NULL DEFAULT 0;
ALTER TABLE alert_config ADD COLUMN IF NOT EXISTS calibrated_at TIMESTAMPTZ;
ALTER TABLE alert_config ADD COLUMN IF NOT EXISTS calibration_metrics JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE TABLE IF NOT EXISTS alert_evaluations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id UUID NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
  event_id UUID NOT NULL REFERENCES risk_events(id) ON DELETE CASCADE,
  matched BOOLEAN NOT NULL,
  lead_hours DOUBLE PRECISION,
  evaluated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  notes TEXT,
  UNIQUE(alert_id, event_id)
);

CREATE INDEX IF NOT EXISTS observations_station_time_idx ON observations(station_id, observed_at DESC);
CREATE INDEX IF NOT EXISTS observations_training_idx ON observations(is_training_eligible, observed_at DESC);
CREATE INDEX IF NOT EXISTS predictions_zone_valid_idx ON predictions(zone_id, valid_at DESC);
CREATE INDEX IF NOT EXISTS alerts_zone_created_idx ON alerts(zone_id, created_at DESC);
CREATE INDEX IF NOT EXISTS risk_events_zone_time_idx ON risk_events(zone_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS alert_evaluations_alert_idx ON alert_evaluations(alert_id);
CREATE INDEX IF NOT EXISTS stations_location_idx ON stations USING GIST(location);
CREATE INDEX IF NOT EXISTS zones_boundary_idx ON zones USING GIST(boundary);
