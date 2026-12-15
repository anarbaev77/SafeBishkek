import { useState } from 'react';
import { api } from '../services/api.js';
import { useRequest } from '../services/useRequest.js';

export default function PlaceSearch({ onSelect }) {
  const [query, setQuery] = useState('');
  const [target, setTarget] = useState('A');
  const search = useRequest();

  function submit(event) {
    event.preventDefault();
    if (query.trim()) search.run(signal => api.searchPlaces(query, signal));
  }

  return (
    <section aria-label="Поиск места">
      <form className="place-search" onSubmit={submit}>
        <label className="search-query">
          Поиск адреса или места
          <input type="search" placeholder="Например, Ала-Тоо" value={query} maxLength={100} required onChange={event => {
            setQuery(event.target.value);
            search.reset();
          }} />
        </label>
        <label>
          Точка маршрута
          <select value={target} onChange={event => setTarget(event.target.value)}>
            <option value="A">A · Откуда</option>
            <option value="B">B · Куда</option>
          </select>
        </label>
        <button className="button-secondary" disabled={!query.trim() || search.status === 'loading'}>Найти</button>
      </form>
      {search.status === 'loading' && <p role="status">Поиск…</p>}
      {search.error && <p role="alert">{search.error.message}</p>}
      {search.data?.items.length === 0 && <p role="status">Места не найдены.</p>}
      {search.data?.items.length > 0 && (
        <ul className="place-results">{search.data.items.map(place => (
          <li key={place.id}>
            <button onClick={() => {
              onSelect(target, { lat: place.lat, lon: place.lon });
              search.reset();
            }}>{place.name}</button>
          </li>
        ))}</ul>
      )}
    </section>
  );
}
