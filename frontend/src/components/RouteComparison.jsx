import { isDemo } from '../services/api.js';

const riskLevels = { low: 'Низкий', moderate: 'Умеренный', high: 'Высокий', critical: 'Критический' };
const unavailableReasons = {
  no_safer_route_within_1_5x_distance: 'Среди проверенных вариантов нет маршрута с меньшим риском в пределах 1,5 длины кратчайшего.',
  no_risk_reduction: 'Среди проверенных вариантов не найден маршрут с меньшим расчётным риском.'
};
const number = new Intl.NumberFormat('ru', { maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat('ru', { style: 'percent', maximumFractionDigits: 1 });

function format(value, formatter, unit = '') {
  return value == null ? 'Нет данных' : formatter.format(value) + unit;
}

function RouteCard({ title, route }) {
  return (
    <article className="route-card">
      <h3>{title}</h3>
      <p>{route.summary}</p>
      <dl>
        <dt>Расстояние</dt>
        <dd>{format(route.distance_m == null ? null : route.distance_m / 1000, number, ' км')}</dd>
        <dt>Время пешком</dt>
        <dd>{format(route.duration_sec == null ? null : route.duration_sec / 60, number, ' мин')}</dd>
        <dt>Индекс риска</dt>
        <dd>{format(route.risk_score, number, ' / 100')}</dd>
        <dt>Уровень риска</dt>
        <dd>{riskLevels[route.risk_level] ?? 'Нет данных'}</dd>
        <dt>Максимальный риск сегмента</dt>
        <dd>{format(route.max_segment_risk, number, ' / 100')}</dd>
        <dt>Полнота данных</dt>
        <dd>{format(route.data_coverage, percent)}</dd>
      </dl>
      {route.warnings.length > 0 && (
        <ul>{route.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
      )}
    </article>
  );
}

export default function RouteComparison({ routes }) {
  if (!routes) return null;
  return (
    <section className="route-comparison" aria-labelledby="comparison-title">
      <h2 id="comparison-title">Сравнение маршрутов</h2>
      <p>{isDemo ? 'Демо: условные маршруты и показатели.' : 'Риск рассчитан по доступным данным. Оценка не гарантирует безопасность.'}</p>
      <div className="route-cards">
        <RouteCard title="Кратчайший маршрут" route={routes.shortest} />
        {routes.safer
          ? <RouteCard title="Более безопасный маршрут" route={routes.safer} />
          : <article className="route-card">
              <h3>Более безопасный маршрут недоступен</h3>
              <p>{unavailableReasons[routes.safer_unavailable_reason] ?? 'Нет подходящего варианта.'}</p>
            </article>}
      </div>
    </section>
  );
}
