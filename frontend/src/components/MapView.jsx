
import CrashMarker from './CrashMarker.jsx';
import { crashes } from '../data/crashes.js';
import HazardFilter from './HazardFilter.jsx';
import { hazards } from '../data/hazards.js';
import HazardMarker from './HazardMarker.jsx';
import { useState } from 'react';
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Tooltip,
  Polyline,
  useMapEvents
} from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { getRoutes } from '../services/mockApi.js';
import RouteComparison from './RouteComparison.jsx';

function MapClickHandler({ onSelect }) {
  useMapEvents({
    click(e) {
      onSelect(e.latlng);
    }
  });

  return null;
}

function MapView() {
  const [pointA, setPointA] = useState(null);
  const [pointB, setPointB] = useState(null);
  const [routes, setRoutes] = useState(null);
  const [error, setError] = useState('');
  const [selectedCategories, setSelectedCategories] = useState([
    'ICE',
    'SNOW',
    'SIDEWALK',
    'LIGHTING'
  ]);
  const [showCrashes, setShowCrashes] = useState(true);

  function handleSelect(position) {
    if (!pointA) {
      setPointA(position);
    } else if (!pointB) {
      setPointB(position);
    }
  }

  function resetPoints() {
    setPointA(null);
    setPointB(null);
    setRoutes(null);
    setError('');
  }

  async function handleBuildRoutes() {
    try {
      setError('');
      const result = await getRoutes(pointA, pointB);
      setRoutes(result);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <p>
        {!pointA
          ? 'Выберите точку A — начало маршрута'
          : !pointB
          ? 'Выберите точку B — конец маршрута'
          : 'Обе точки выбраны'}
      </p>

      <div className="route-actions">
        <button onClick={resetPoints}>Сбросить точки</button>
        <button onClick={handleBuildRoutes} disabled={!pointA || !pointB}>
          Построить маршруты
        </button>
      </div>

      {error && <p role="alert">{error}</p>}

      <HazardFilter
        selected={selectedCategories}
        onChange={setSelectedCategories}
        showCrashes={showCrashes}
        onCrashesChange={setShowCrashes}
      />

      <MapContainer
        className="safety-map"
        center={[42.8746, 74.5698]}
        zoom={13}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapClickHandler onSelect={handleSelect} />

{hazards
  .filter(hazard =>
    hazard.status === 'confirmed' &&
    hazard.active &&
    selectedCategories.includes(hazard.category)
  )
  .map(hazard => (
    <HazardMarker
      key={hazard.id}
      hazard={hazard}
    />
  ))}





        {showCrashes && crashes.map(crash => (
          <CrashMarker key={crash.id} crash={crash} />
        ))}

        {pointA && (
          <CircleMarker
            center={pointA}
            radius={10}
            pathOptions={{ color: 'green' }}
          >
            <Tooltip permanent>A</Tooltip>
          </CircleMarker>
        )}

        {pointB && (
          <CircleMarker
            center={pointB}
            radius={10}
            pathOptions={{ color: 'blue' }}
          >
            <Tooltip permanent>B</Tooltip>
          </CircleMarker>
        )}

{routes && (
  <>
    <Polyline
      positions={routes.shortest.coordinates}
      pathOptions={{
        color: '#e59b35',
        weight: 5,
        opacity: 0.9,
        dashArray: '8 6'
      }}
    />

    <Polyline
      positions={routes.safer.coordinates}
      pathOptions={{
        color: '#16803d',
        weight: 5,
        opacity: 0.9,
        dashArray: '8 6'
      }}
    />
  </>
)}

      </MapContainer>

      <RouteComparison routes={routes} />
    </div>
  );
}

export default MapView;
