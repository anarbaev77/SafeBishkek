import { useEffect, useState } from 'react';
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, ZoomControl, useMapEvents } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { api, getDemoPoints, isDemo } from '../services/api.js';
import { useRequest } from '../services/useRequest.js';
import { hazardCategories, isPublicHazard } from '../data/hazardCategories.js';
import HazardFilter from './HazardFilter.jsx';
import HazardMarker from './HazardMarker.jsx';
import HazardReport from './HazardReport.jsx';
import PlaceSearch from './PlaceSearch.jsx';
import RouteComparison from './RouteComparison.jsx';
import Environment from './Environment.jsx';
import demoHazards from '../../../Data/demo/demo_hazards.json';
import { hazardGlyphs } from './hazardAppearance.js';

const defaultCenter = [42.8746, 74.6035];
const shortestStyle = { color: '#2878b8', weight: 5, dashArray: '8 6' };
const saferStyle = { color: '#158562', weight: 5 };
const demoShortestStyle = { ...shortestStyle, dashArray: '4 7' };
const demoSaferStyle = { ...saferStyle, dashArray: '8 4 2 4' };

function toLeaflet({ lat, lon }) {
  return [lat, lon];
}

function routePositions(route) {
  return route.geometry.coordinates.map(([lon, lat]) => [lat, lon]);
}

function MapEvents({ onSelect, focus }) {
  const map = useMapEvents({
    click(event) {
      onSelect({ lat: event.latlng.lat, lon: event.latlng.lng });
    }
  });

  useEffect(() => {
    if (focus) map.panTo(toLeaflet(focus));
  }, [focus, map]);

  return null;
}

function useHazards() {
  const { run, ...request } = useRequest();
  const [expiredAt, setExpiredAt] = useState(0);
  const items = request.data?.items;
  const now = Math.max(request.data?.receivedAt ?? 0, expiredAt);

  async function load(signal) {
    const { items } = await api.getHazards(undefined, signal);
    return { items, receivedAt: Date.now() };
  }

  useEffect(() => {
    run(load);
  }, [run]);

  useEffect(() => {
    if (!items?.length) return;
    const nextExpiry = Math.min(...items
      .filter(hazard => isPublicHazard(hazard, now) && hazard.expires_at !== null)
      .map(hazard => Date.parse(hazard.expires_at)));
    if (!Number.isFinite(nextExpiry)) return;
    const timer = setTimeout(() => setExpiredAt(Date.now()),
      Math.min(Math.max(0, nextExpiry - Date.now()), 2_147_483_647));
    return () => clearTimeout(timer);
  }, [items, now]);

  return { ...request, items: items?.filter(hazard => isPublicHazard(hazard, now)) ?? [],
    refresh: () => run(load) };
}

export default function MapView() {
  const [points, setPoints] = useState({ A: null, B: null });
  const [focus, setFocus] = useState(null);
  const [selectedCategories, setSelectedCategories] = useState(Object.keys(hazardCategories));
  const [isReporting, setIsReporting] = useState(false);
  const [reportLocation, setReportLocation] = useState(null);
  const routes = useRequest();
  const demoPoints = useRequest();
  const hazards = useHazards();
  const [showDemoHazards, setShowDemoHazards] = useState(false);

  function choosePoint(target, position, pan = false) {
    demoPoints.reset();
    routes.reset();
    setPoints(current => ({ ...current, [target]: position }));
    if (pan) setFocus(position);
  }

  function handleMapClick(position) {
    if (isReporting) setReportLocation(position);
    else if (!points.A) choosePoint('A', position);
    else if (!points.B) choosePoint('B', position);
  }

  function resetPoints() {
    routes.reset();
    demoPoints.reset();
    setPoints({ A: null, B: null });
  }
const canRoute = points.A && points.B && routes.status !== 'loading';
const allHazards = !isDemo && showDemoHazards
  ? [...hazards.items, ...demoHazards.items.filter(hazard =>
      hazard.status === 'approved' && hazard.expires_at === null)]
  : hazards.items;

const visibleHazards = allHazards.filter(hazard =>
  selectedCategories.includes(hazard.category));

const routeError = routes.error;
const noRoute = routeError?.code === 'ROUTE_NOT_FOUND';

  return (
    <div className="map-workspace">
      <aside className="workspace-sidebar" aria-label="Маршруты и слои карты">
        <section className="planner" aria-labelledby="planner-title">
          <div className="section-title">
            <h2 id="planner-title">Планирование маршрута</h2>
            {isDemo && <span className="demo-badge" title="Опасности и маршруты условные">Демо</span>}
          </div>
          <p className="planner-intro">Сравните пешеходные маршруты перед выходом.</p>
          <div className="point-status">
            <div><span className="point-token point-a">A</span><span><strong>Откуда</strong>
              <small>{points.A ? 'Точка выбрана' : 'Начало маршрута'}</small></span></div>
            <div><span className="point-token point-b">B</span><span><strong>Куда</strong>
              <small>{points.B ? 'Точка выбрана' : 'Конец маршрута'}</small></span></div>
          </div>
          <PlaceSearch onSelect={(target, position) => choosePoint(target, position, true)} />
          <p className="planner-hint">{!points.A ? 'Выберите точку A — начало маршрута'
            : !points.B ? 'Выберите точку B — конец маршрута' : 'Обе точки выбраны'}</p>
          <div className="route-actions planner-actions">
            <button className="button-secondary" onClick={resetPoints}>Сбросить точки</button>
            <button disabled={!canRoute} onClick={() =>
              routes.run(signal => api.getRoutes(points.A, points.B, signal))
            }>{routes.status === 'loading' ? 'Строим маршруты…' : 'Построить маршруты'}</button>
          </div>
          {isDemo && <button className="button-text" onClick={() => demoPoints.run(async signal => {
            const [A, B] = await getDemoPoints();
            signal.throwIfAborted();
            routes.reset();
            setPoints({ A, B });
            setFocus(A);
          })} disabled={demoPoints.status === 'loading'}>Выбрать контрольные точки</button>}
          {demoPoints.error && <p role="alert">{demoPoints.error.message}</p>}
          {routes.status === 'loading' && <p role="status">Загрузка маршрутов…</p>}
          {noRoute && <p role="status">Маршрут не найден. {routeError.message}</p>}
          {routeError && !noRoute && <p role="alert">{routeError.message}</p>}
        </section>

        <RouteComparison routes={routes.data} />
        {routes.status === 'idle' && <section className="route-placeholder">
          <h3>Здесь появятся маршруты</h3>
          <p>Выберите начало и конец пути, чтобы сравнить варианты.</p>
        </section>}

        {<section className="report-panel">
          <button className="button-secondary report-toggle" onClick={() => {
            setIsReporting(!isReporting);
            setReportLocation(null);
          }}>{isReporting ? 'Отменить сообщение' : 'Сообщить об опасности'}</button>
          {isReporting && <p role="status">{reportLocation
            ? 'Место выбрано. Нажмите на карту, чтобы изменить его.'
            : 'Выберите место опасности на карте.'}</p>}
          {isReporting && reportLocation &&
            <HazardReport key={reportLocation.lat + ',' + reportLocation.lon} location={reportLocation}
              onChangeLocation={() => setReportLocation(null)}
              onClose={() => {
                setIsReporting(false);
                setReportLocation(null);
              }} />}
        </section>}
        {!isDemo && <Environment />}
      </aside>

      <section className="map-panel" aria-labelledby="map-title">
        <h2 id="map-title" className="visually-hidden">Карта Бишкека</h2>
        <MapContainer className="safety-map" center={defaultCenter} zoom={13} zoomControl={false}>
          <ZoomControl position="topright" />
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MapEvents onSelect={handleMapClick} focus={focus} />
          {visibleHazards.map(hazard => <HazardMarker key={hazard.id} hazard={hazard} />)}
          {Object.entries(points).map(([label, position]) => position && (
            <CircleMarker key={label} center={toLeaflet(position)} radius={9}
              interactive={false} pathOptions={{ color: '#fff', weight: 2, fillOpacity: 1,
                fillColor: label === 'A' ? '#2878b8' : '#c93548' }}>
              <Tooltip permanent direction="center" className="point-label">{label}</Tooltip>
            </CircleMarker>
          ))}
          {reportLocation && (
            <CircleMarker center={toLeaflet(reportLocation)} radius={8} interactive={false}
              pathOptions={{ color: '#9f1239' }}><Tooltip permanent>Место сообщения</Tooltip></CircleMarker>
          )}
          {routes.data && <Polyline positions={routePositions(routes.data.shortest)}
            pathOptions={isDemo ? demoShortestStyle : shortestStyle} interactive={false} />}
          {routes.data?.safer && <Polyline positions={routePositions(routes.data.safer)}
            pathOptions={isDemo ? demoSaferStyle : saferStyle} interactive={false} />}
        </MapContainer>
        <div className="map-legend" aria-label="Легенда карты">
          <strong>Легенда карты</strong>
          <ul>{Object.entries(hazardCategories).map(([id, category]) => (
            <li key={id}><span style={{ color: category.color }} aria-hidden="true">{hazardGlyphs[id]}</span>{category.label}</li>
          ))}</ul>
          {routes.data && <div className="route-legend" aria-label="Легенда маршрутов">
            <span className="legend-shortest">Кратчайший</span>
            {routes.data.safer && <span className="legend-safer">Более безопасный</span>}
          </div>}
        </div>
      </section>
      <section className="map-layers" aria-label="Слои карты">
        <HazardFilter selected={selectedCategories} onChange={setSelectedCategories}
       />{!isDemo && (
  <div>
    <button
      className="button-secondary"
      onClick={() => setShowDemoHazards(!showDemoHazards)}
    >
      {showDemoHazards
        ? 'Скрыть демо-опасности'
        : 'Показать демо-опасности'}
    </button>

    {showDemoHazards && (
      <p role="status">
        ДЕМО: 10 условных опасностей.
        Не являются реальными и не влияют на расчёт маршрута.
      </p>
    )}
  </div>
)}
        {hazards.status === 'loading' && <p role="status">Загрузка опасностей…</p>}
        {hazards.error && <div className="route-actions">
          <p role="alert">{hazards.error.message}</p>
          <button onClick={hazards.refresh}>Повторить загрузку опасностей</button>
        </div>}
        {hazards.status === 'success' && visibleHazards.length === 0 &&
          <p role="status">Нет опасностей по выбранным фильтрам.</p>}
      </section>
    </div>
  );
}
