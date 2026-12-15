import { useEffect, useState } from 'react';
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMapEvents } from 'react-leaflet';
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

const defaultCenter = [42.8746, 74.6035];
const shortestStyle = { color: '#b45309', weight: 5, dashArray: '8 6' };
const saferStyle = { color: '#16803d', weight: 5 };
const demoShortestStyle = { ...shortestStyle, dashArray: '4 7' };
const demoSaferStyle = { ...saferStyle, dashArray: '4 7' };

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
  const visibleHazards = hazards.items.filter(hazard => selectedCategories.includes(hazard.category));
  const routeError = routes.error;
  const noRoute = routeError?.code === 'ROUTE_NOT_FOUND';

  return (
    <div>
      {isDemo && <p className="demo-warning">Деморежим. Опасности и маршруты условные.</p>}
      <PlaceSearch onSelect={(target, position) => choosePoint(target, position, true)} />
      <p>{!points.A ? 'Выберите точку A — начало маршрута'
        : !points.B ? 'Выберите точку B — конец маршрута' : 'Обе точки выбраны'}</p>
      <div className="route-actions">
        <button onClick={resetPoints}>Сбросить точки</button>
        <button disabled={!canRoute} onClick={() =>
          routes.run(signal => api.getRoutes(points.A, points.B, signal))
        }>{routes.status === 'loading' ? 'Строим маршруты…' : 'Построить маршруты'}</button>
        {isDemo && <button onClick={() => demoPoints.run(async signal => {
          const [A, B] = await getDemoPoints();
          signal.throwIfAborted();
          routes.reset();
          setPoints({ A, B });
          setFocus(A);
        })} disabled={demoPoints.status === 'loading'}>Выбрать контрольные точки</button>}
        {!isDemo && <button onClick={() => {
          setIsReporting(!isReporting);
          setReportLocation(null);
        }}>{isReporting ? 'Отменить сообщение' : 'Сообщить об опасности'}</button>}
      </div>
      {demoPoints.error && <p role="alert">{demoPoints.error.message}</p>}
      {routes.status === 'loading' && <p role="status">Загрузка маршрутов…</p>}
      {noRoute && <p role="status">Маршрут не найден. {routeError.message}</p>}
      {routeError && !noRoute && <p role="alert">{routeError.message}</p>}
      {isReporting && <p role="status">{reportLocation
        ? 'Место выбрано. Нажмите на карту, чтобы изменить его.'
        : 'Выберите место опасности на карте.'}</p>}
      <HazardFilter selected={selectedCategories} onChange={setSelectedCategories} />
      {hazards.status === 'loading' && <p role="status">Загрузка опасностей…</p>}
      {hazards.error && <div className="route-actions">
        <p role="alert">{hazards.error.message}</p>
        <button onClick={hazards.refresh}>Повторить загрузку опасностей</button>
      </div>}
      {hazards.status === 'success' && visibleHazards.length === 0 &&
        <p role="status">Нет опасностей по выбранным фильтрам.</p>}

      <MapContainer className="safety-map" center={defaultCenter} zoom={13}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <MapEvents onSelect={handleMapClick} focus={focus} />
        {visibleHazards.map(hazard => <HazardMarker key={hazard.id} hazard={hazard} />)}
        {Object.entries(points).map(([label, position]) => position && (
          <CircleMarker key={label} center={toLeaflet(position)} radius={9}
            interactive={false} pathOptions={{ color: label === 'A' ? '#16803d' : '#1d4ed8' }}>
            <Tooltip permanent>{label}</Tooltip>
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

      {isReporting && reportLocation &&
        <HazardReport key={reportLocation.lat + ',' + reportLocation.lon} location={reportLocation} />}
      <RouteComparison routes={routes.data} />
      {!isDemo && <Environment />}
    </div>
  );
}
