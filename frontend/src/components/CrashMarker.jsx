import { divIcon } from 'leaflet';
import { Marker, Popup } from 'react-leaflet';

const crashIcon = divIcon({
  className: 'crash-marker',
  html: '<span class="crash-symbol" aria-hidden="true">!</span>',
  iconSize: [44, 44],
  iconAnchor: [22, 22],
  popupAnchor: [0, -18]
});

function CrashMarker({ crash }) {
  const label = `Демо-ДТП: ${crash.location}`;

  return (
    <Marker
      position={crash.position}
      icon={crashIcon}
      title={label}
      alt={label}
      bubblingMouseEvents={false}
    >
      <Popup maxWidth={220} minWidth={140} autoPanPadding={[16, 16]}>
        <strong>ДТП · Демо-данные</strong>
        <p>{crash.location}</p>
        <p>{crash.type} · <time dateTime={crash.date}>{crash.dateLabel}</time></p>
      </Popup>
    </Marker>
  );
}

export default CrashMarker;
