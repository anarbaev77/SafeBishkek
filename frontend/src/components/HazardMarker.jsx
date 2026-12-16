
import { divIcon, point } from 'leaflet';
import { Marker, Popup } from 'react-leaflet';
import { hazardGlyphs } from './hazardAppearance.js';
import { hazardCategories } from '../data/hazardCategories.js';

const icons = Object.fromEntries(Object.entries(hazardCategories).map(([category, { color }]) => [
  category,
  divIcon({
    className: 'hazard-marker',
    html: `<span aria-hidden="true" style="background:${color}">${hazardGlyphs[category]}</span>`,
    iconSize: [44, 44],
    iconAnchor: [22, 22],
    popupAnchor: [0, -16]
  })
]));

const testIcons = Object.fromEntries(Object.entries(hazardCategories).map(([category, { color }]) => [
  category,
  divIcon({
    className: 'hazard-marker',
    html: `
      <span aria-hidden="true" style="background:${color}">${hazardGlyphs[category]}</span>
      <div style="position:absolute;top:46px;left:50%;transform:translateX(-50%);background:#fef3c7;color:#92400e;border:2px solid #d97706;border-radius:5px;padding:3px 6px;font-size:11px;font-weight:800;white-space:nowrap;">
        TEST/DEMO
      </div>
    `,
    iconSize: [44, 44],
    iconAnchor: [22, 22],
    popupAnchor: [0, -16]
  })
]));

const popupPadding = point(12, 12);

const sourceLabels = {
  demo: 'Демо-данные',
  model: 'Модельные данные',
  real: 'Пользовательский или полевой источник'
};

export default function HazardMarker({ hazard }) {
  const { label } = hazardCategories[hazard.category];

  const isTest = hazard.description
    ?.trimStart()
    .startsWith('TEST/DEMO');

  const sourceLabel = isTest
    ? 'Тестовая запись'
    : sourceLabels[hazard.source];

  return (
    <Marker
      position={[hazard.location.lat, hazard.location.lon]}
      icon={isTest ? testIcons[hazard.category] : icons[hazard.category]}
      title={isTest ? `TEST/DEMO · ${label}` : `${label} · ${sourceLabel}`}
      bubblingMouseEvents={false}
    >
      <Popup className="hazard-popup" maxWidth={210} autoPanPadding={popupPadding}>
        <strong>{label}</strong>

        {isTest && (
          <p style={{
            background: '#fef3c7',
            color: '#92400e',
            border: '2px solid #d97706',
            borderRadius: '6px',
            padding: '8px',
            fontWeight: 800
          }}>
            TEST/DEMO — NOT A REAL HAZARD
          </p>
        )}

        <p className="source-badge">{sourceLabel}</p>
        <p>{hazard.description}</p>
        <p className="hazard-severity">
          Серьёзность <strong>{hazard.severity} / 5</strong>
        </p>
      </Popup>
    </Marker>
  );
}
