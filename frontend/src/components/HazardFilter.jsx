
const categories = [
  { id: 'ICE', name: 'Гололёд', color: '#dc2626' },
  { id: 'SNOW', name: 'Снежные валы', color: '#2563eb' },
  { id: 'SIDEWALK', name: 'Проблемы тротуаров', color: '#ea580c' },
  { id: 'LIGHTING', name: 'Плохое освещение', color: '#9333ea' }
];

function HazardFilter({ selected, onChange, showCrashes, onCrashesChange }) {
  function toggleCategory(id) {
    if (selected.includes(id)) {
      onChange(selected.filter(item => item !== id));
    } else {
      onChange([...selected, id]);
    }
  }

  return (
    <div className="hazard-filter">
      <h3>Опасности на карте</h3>

      <p className="demo-warning">
        Демонстрационные данные. Не отражают реальные опасности.
      </p>

      <div className="filter-options">
        {categories.map(category => (
          <label key={category.id} className="filter-item">
            <input
              type="checkbox"
              checked={selected.includes(category.id)}
              onChange={() => toggleCategory(category.id)}
            />
            <span
              className="legend-dot"
              style={{ backgroundColor: category.color }}
            />
            {category.name}
          </label>
        ))}
        <label className="filter-item">
          <input
            type="checkbox"
            checked={showCrashes}
            onChange={event => onCrashesChange(event.target.checked)}
          />
          <span className="crash-symbol" aria-hidden="true">!</span>
          ДТП
        </label>
      </div>
    </div>
  );
}

export default HazardFilter;
