import { api } from '../services/api.js';
import { useRequest } from '../services/useRequest.js';

const time = new Intl.DateTimeFormat('ru', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Bishkek'
});
const number = new Intl.NumberFormat('ru');
const formatTime = value => value == null ? 'Время неизвестно' : time.format(new Date(value));
const measure = (value, units) => value == null ? 'Нет данных' : number.format(value) + ' ' + units;

export default function Environment() {
  const environment = useRequest();
  const data = environment.data;
  return (
    <section className="environment">
      <h2>Погода и качество воздуха</h2>
      <button disabled={environment.status === 'loading'}
        onClick={() => environment.run(signal => api.getEnvironment(signal))}>
        {data ? 'Обновить данные' : 'Загрузить данные'}
      </button>
      {environment.status === 'loading' && <p role="status">Загрузка данных…</p>}
      {environment.error && <p role="alert">{environment.error.message}</p>}
      {data && <>
        <p>{data.source}{data.data_type === 'model' && ' · Модельные данные'}</p>
        <p>Температура: {measure(data.temperature_c, '°C')} · {formatTime(data.weather_valid_at === undefined ? data.valid_at : data.weather_valid_at)}</p>
        <p>PM2.5: {measure(data.pm25, 'мкг/м³')} · PM10: {measure(data.pm10, 'мкг/м³')} · {formatTime(data.air_quality_valid_at === undefined ? data.valid_at : data.air_quality_valid_at)}</p>
        {data.limitations.length > 0 && (
          <ul>{data.limitations.map(message => <li key={message}>{message}</li>)}</ul>
        )}
      </>}
    </section>
  );
}
