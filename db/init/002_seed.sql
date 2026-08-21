INSERT INTO zones (name, department, center_lat, center_lon, boundary)
VALUES
  ('Guatemala', 'Guatemala', 14.6349, -90.5069, ST_GeogFromText('POLYGON((-90.95 14.35,-90.15 14.35,-90.15 14.95,-90.95 14.95,-90.95 14.35))')),
  ('Sacatepéquez', 'Sacatepéquez', 14.5586, -90.7339, ST_GeogFromText('POLYGON((-91.05 14.35,-90.55 14.35,-90.55 14.80,-91.05 14.80,-91.05 14.35))')),
  ('Escuintla', 'Escuintla', 14.3050, -90.7850, ST_GeogFromText('POLYGON((-91.35 13.80,-90.35 13.80,-90.35 14.55,-91.35 14.55,-91.35 13.80))')),
  ('Quetzaltenango', 'Quetzaltenango', 14.8347, -91.5180, ST_GeogFromText('POLYGON((-92.05 14.50,-91.05 14.50,-91.05 15.20,-92.05 15.20,-92.05 14.50))')),
  ('Alta Verapaz', 'Alta Verapaz', 15.4700, -90.3700, ST_GeogFromText('POLYGON((-91.15 14.85,-89.70 14.85,-89.70 16.15,-91.15 16.15,-91.15 14.85))'))
ON CONFLICT (department) DO NOTHING;

INSERT INTO stations (source, external_id, zone_id, location)
SELECT 'open-meteo', 'center-' || department, id, ST_SetSRID(ST_MakePoint(center_lon, center_lat), 4326)::geography
FROM zones
ON CONFLICT (source, external_id) DO NOTHING;

INSERT INTO alert_config (zone_id)
SELECT id FROM zones
ON CONFLICT (zone_id) DO NOTHING;

INSERT INTO source_status (source)
VALUES ('open-meteo')
ON CONFLICT (source) DO NOTHING;

