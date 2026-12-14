
import { CircleMarker, Popup } from 'react-leaflet';

const categories = {
  ICE: { name: 'Гололёд', color: '#dc2626' },
  SNOW: { name: 'Снег', color: '#2563eb' },
  SIDEWALK: { name: 'Проблемы тротуаров', color: '#ea580c' },
  LIGHTING: { name: 'Плохое освещение', color: '#9333ea' }
};

function HazardMarker({ hazard }) {
  const category = categories[hazard.category] || {
    name: 'Другая опасность',
    color: '#777777'
  };

  return (
    <CircleMarker
      center={[hazard.latitude, hazard.longitude]}
      radius={6 + hazard.severity * 2}
      bubblingMouseEvents={false}
      pathOptions={{
        color: category.color,
        fillColor: category.color,
        fillOpacity: 0.8,
        weight: 2
      }}
    >
      <Popup>
        <strong>{category.name}</strong>
        <p>{hazard.description}</p>
        <p>Серьёзность: {hazard.severity}/3</p>
        <p>Номер: {hazard.id}</p>
        <p>Демонстрационные данные</p>
      </Popup>
    </CircleMarker>
  );
}

export default HazardMarker;
