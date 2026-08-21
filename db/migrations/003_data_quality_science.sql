BEGIN;

ALTER TABLE observations ADD COLUMN IF NOT EXISTS quality_status TEXT NOT NULL DEFAULT 'valid';
ALTER TABLE observations ADD COLUMN IF NOT EXISTS quality_flags JSONB NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE observations ADD COLUMN IF NOT EXISTS is_training_eligible BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE observations DROP CONSTRAINT IF EXISTS observations_quality_status_check;
ALTER TABLE observations ADD CONSTRAINT observations_quality_status_check
  CHECK (quality_status IN ('valid', 'flagged', 'rejected'));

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

CREATE INDEX IF NOT EXISTS observations_training_idx ON observations(is_training_eligible, observed_at DESC);
CREATE INDEX IF NOT EXISTS risk_events_zone_time_idx ON risk_events(zone_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS alert_evaluations_alert_idx ON alert_evaluations(alert_id);

COMMIT;

