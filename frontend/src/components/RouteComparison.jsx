
function RouteComparison({ routes }) {
  if (!routes) return null;

  return (
    <div className="route-comparison">
      <h2>Сравнение маршрутов</h2>
      <p>Демонстрационные данные</p>

      <div className="route-cards">
        <div className="route-card">
          <h3>Кратчайший маршрут</h3>
          <p>Расстояние: {routes.shortest.distance} м</p>
          <p>Время: {routes.shortest.duration} мин</p>
          <p>Риск: {routes.shortest.risk}/100</p>
        </div>

        <div className="route-card">
          <h3>Более безопасный маршрут</h3>
          <p>Расстояние: {routes.safer.distance} м</p>
          <p>Время: {routes.safer.duration} мин</p>
          <p>Риск: {routes.safer.risk}/100</p>
        </div>
      </div>
    </div>
  );
}

export default RouteComparison;
