import { divIcon, point } from 'leaflet';
import { Marker, Popup } from 'react-leaflet';
import { hazardCategories } from '../data/hazardCategories.js';

const icons = Object.fromEntries(Object.entries(hazardCategories).map(([category, { color }]) => [
  category,
  divIcon({
    className: 'hazard-marker',
    html: '<span aria-hidden="true" style="background:' + color + '">!</span>',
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
  return (
    <Marker
      position={[hazard.location.lat, hazard.location.lon]}
      icon={icons[hazard.category]}
      title={label + ' · ' + sourceLabels[hazard.source]}
      bubblingMouseEvents={false}
    >
      <Popup maxWidth={210} autoPanPadding={popupPadding}>
        <strong>{label}</strong>
        <p>{sourceLabels[hazard.source]}</p>
        <p>{hazard.description}</p>
        <p>Серьёзность: {hazard.severity} / 5</p>
      </Popup>
    </Marker>
  );
}
