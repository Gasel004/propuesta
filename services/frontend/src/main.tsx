import 'leaflet/dist/leaflet.css';
import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet';
import './styles.css';

type Current = {
  observedAt?: string;
  temperatureC?: number;
  precipitationMm?: number;
  humidityPct?: number;
  windKmh?: number;
  pressureHpa?: number;
  cloudPct?: number;
  uvIndex?: number;
};
type Prediction = { horizonHours: number; validAt: string; temperatureC?: number; precipitationMm?: number; humidityPct?: number; windKmh?: number; };
type Zone = { id: string; name: string; department: string; center_lat: number; center_lon: number; current: Current; predictions: Prediction[]; alert: { level: string; score: number; title: string; message: string } | null };
type Overview = { generatedAt: string; zones: Zone[] };

const emptyOverview: Overview = { generatedAt: new Date().toISOString(), zones: [] };

function format(value: number | undefined, suffix = '') {
  return value === undefined || value === null ? '—' : `${value.toFixed(1)}${suffix}`;
}

function alertColor(level: string | undefined) {
  return { green: '#2f855a', yellow: '#b7791f', orange: '#c05621', red: '#c53030' }[level ?? 'green'] ?? '#2f855a';
}

function App() {
  const [overview, setOverview] = useState<Overview>(emptyOverview);
  const [selected, setSelected] = useState<string>('');
  const [error, setError] = useState('');

  async function load() {
    try {
      const response = await fetch('/api/overview');
      if (!response.ok) throw new Error('No se pudo consultar la API');
      const data = await response.json() as Overview;
      setOverview(data);
      setSelected((current) => current || data.zones[0]?.department || '');
      setError('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Servicio no disponible');
    }
  }

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const activeZone = useMemo(() => overview.zones.find((zone) => zone.department === selected) ?? overview.zones[0], [overview.zones, selected]);
  const alertCount = overview.zones.filter((zone) => zone.alert && zone.alert.level !== 'green').length;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div><span className="eyebrow">INTELIGENCIA CLIMÁTICA</span><h1>Clima<span>Sense</span></h1></div>
        <div className="header-status"><span className="status-dot" /> Sistema operativo <button onClick={load} aria-label="Actualizar datos">↻</button></div>
      </header>
      <main>
        <section className="hero-row">
          <div><p className="eyebrow">GUATEMALA · MONITOREO EN TIEMPO REAL</p><h2>El clima, explicado para decidir mejor.</h2><p className="muted">Predicciones multi-horizonte y alertas complementarias para comunidades, agricultores e instituciones.</p></div>
          <div className="metric-card"><span>Alertas activas</span><strong>{alertCount}</strong><small>de {overview.zones.length || 5} zonas monitoreadas</small></div>
        </section>
        {error && <div className="notice warning">{error}. Verifique que los contenedores estén activos.</div>}
        <section className="dashboard-grid">
          <div className="panel map-panel">
            <div className="panel-heading"><div><span className="eyebrow">MAPA CLIMÁTICO</span><h3>Panorama regional</h3></div><span className="live-pill">● ACTUALIZADO</span></div>
            <MapContainer center={[14.65, -90.8]} zoom={7} scrollWheelZoom={false} className="map">
              <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
              {overview.zones.map((zone) => <CircleMarker key={zone.id} center={[zone.center_lat, zone.center_lon]} radius={12} pathOptions={{ color: alertColor(zone.alert?.level), fillColor: alertColor(zone.alert?.level), fillOpacity: 0.8 }} eventHandlers={{ click: () => setSelected(zone.department) }}><Popup><strong>{zone.department}</strong><br />Temperatura: {format(zone.current?.temperatureC, ' °C')}<br />Riesgo: {zone.alert?.level ?? 'green'}</Popup></CircleMarker>)}
            </MapContainer>
            <div className="legend"><span><i className="green" /> Informativa</span><span><i className="yellow" /> Precaución</span><span><i className="orange" /> Alerta</span><span><i className="red" /> Emergencia</span></div>
          </div>
          <div className="panel selected-panel">
            <div className="panel-heading"><div><span className="eyebrow">ZONA SELECCIONADA</span><h3>{activeZone?.department ?? 'Sin datos'}</h3></div><span className="level-badge" style={{ background: alertColor(activeZone?.alert?.level) }}>{activeZone?.alert?.level ?? 'green'}</span></div>
            <div className="current-weather"><div><span className="weather-icon">☼</span><strong>{format(activeZone?.current?.temperatureC, '°')}</strong><span>Temperatura actual</span></div><div className="weather-details"><span>Humedad <b>{format(activeZone?.current?.humidityPct, '%')}</b></span><span>Viento <b>{format(activeZone?.current?.windKmh, ' km/h')}</b></span><span>Presión <b>{format(activeZone?.current?.pressureHpa, ' hPa')}</b></span><span>UV <b>{format(activeZone?.current?.uvIndex)}</b></span></div></div>
            <div className="risk-box"><span>Índice de Riesgo Climático</span><strong>{activeZone?.alert?.score?.toFixed(2) ?? '0.00'}</strong><p>{activeZone?.alert?.message ?? 'Sin alertas activas para esta zona.'}</p></div>
            <label className="select-label">Cambiar zona<select value={selected} onChange={(event) => setSelected(event.target.value)}>{overview.zones.map((zone) => <option key={zone.id} value={zone.department}>{zone.department}</option>)}</select></label>
          </div>
        </section>
        <section className="panel forecast-panel"><div className="panel-heading"><div><span className="eyebrow">MODELO PREDICTIVO</span><h3>Pronóstico multi-horizonte</h3></div><span className="model-chip">LSTM / BASELINE</span></div><div className="forecast-list">{(activeZone?.predictions ?? []).map((prediction) => <div className="forecast-item" key={prediction.horizonHours}><span className="forecast-time">+{prediction.horizonHours}h</span><strong>{format(prediction.temperatureC, '°')}</strong><span>💧 {format(prediction.precipitationMm, ' mm')}</span><span>Humedad {format(prediction.humidityPct, '%')}</span><span>Viento {format(prediction.windKmh, ' km/h')}</span></div>)}{!activeZone?.predictions?.length && <div className="empty-state">Esperando el primer ciclo de predicción.</div>}</div></section>
        <section className="zones-section"><div className="section-heading"><div><span className="eyebrow">COBERTURA INICIAL</span><h3>Estado por departamento</h3></div><span className="muted">Actualización automática cada 15 minutos</span></div><div className="zone-cards">{overview.zones.map((zone) => <button className={`zone-card ${selected === zone.department ? 'selected' : ''}`} key={zone.id} onClick={() => setSelected(zone.department)}><span className="zone-accent" style={{ background: alertColor(zone.alert?.level) }} /><span className="zone-name">{zone.department}</span><strong>{format(zone.current?.temperatureC, ' °C')}</strong><small>{zone.alert?.level ?? 'Sin alerta'} · IRC {zone.alert?.score?.toFixed(2) ?? '0.00'}</small></button>)}</div></section>
      </main>
      <footer><span>ClimaSense v0.1 · Proyecto académico</span><span>Complementario a las fuentes oficiales de INSIVUMEH y CONRED</span></footer>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);

