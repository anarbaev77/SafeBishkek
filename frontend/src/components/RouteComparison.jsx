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

function RouteCard({ title, route, variant }) {
  return (
    <article className="route-card" data-variant={variant}>
      <h3>{title}</h3>
      <dl className="route-facts">
        <div>
          <dt>Расстояние</dt>
          <dd>{format(route.distance_m == null ? null : route.distance_m / 1000, number, ' км')}</dd>
        </div>
        <div>
          <dt>Время пешком</dt>
          <dd>{format(route.duration_sec == null ? null : route.duration_sec / 60, number, ' мин')}</dd>
        </div>
      </dl>
      <div className="risk-summary" data-risk={route.risk_level}>
        <div>
          <span>Индекс риска</span>
          <strong>{format(route.risk_score, number, ' / 100')}</strong>
        </div>
        <span className="risk-pill">{riskLevels[route.risk_level] ?? 'Нет данных'}</span>
        {route.risk_score != null && <meter min={0} max={100} value={route.risk_score} aria-label="Индекс риска" />}
      </div>
      <p className="route-coverage"><span>Полнота данных</span><strong>{format(route.data_coverage, percent)}</strong></p>
      <details className="route-details">
        <summary>Почему этот маршрут?</summary>
        <p>{route.summary}</p>
        <p>Максимальный риск сегмента: {format(route.max_segment_risk, number, ' / 100')}</p>
      </details>
      {route.warnings.length > 0 && (
        <ul className="route-warnings">{route.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
      )}
    </article>
  );
}

export default function RouteComparison({ routes }) {
  if (!routes) return null;
  return (
    <section className="route-comparison" aria-labelledby="comparison-title">
      <details className="comparison-details" open>
        <summary><h2 id="comparison-title">Сравнение маршрутов</h2></summary>
        <p className="route-note">{isDemo ? 'Демо: условные маршруты и показатели.' : 'Риск рассчитан по доступным данным. Оценка не гарантирует безопасность.'}</p>
        <div className="route-cards">
          <RouteCard title="Кратчайший маршрут" route={routes.shortest} variant="shortest" />
          {routes.safer
            ? <RouteCard title="Более безопасный маршрут" route={routes.safer} variant="safer" />
            : <article className="route-card">
                <h3>Более безопасный маршрут недоступен</h3>
                <p>{unavailableReasons[routes.safer_unavailable_reason] ?? 'Нет подходящего варианта.'}</p>
              </article>}
        </div>
      </details>
    </section>
  );
}
