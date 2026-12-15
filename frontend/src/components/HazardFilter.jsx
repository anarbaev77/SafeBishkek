import { hazardCategories } from '../data/hazardCategories.js';

export default function HazardFilter({ selected, onChange }) {
  return (
    <fieldset className="hazard-filter">
      <legend>Опасности на карте</legend>
      <div className="filter-options">
        {Object.entries(hazardCategories).map(([category, { label, color }]) => (
          <label key={category} className="filter-item">
            <input
              type="checkbox"
              checked={selected.includes(category)}
              onChange={event => onChange(event.target.checked
                ? [...selected, category]
                : selected.filter(value => value !== category))}
            />
            <span className="legend-dot" style={{ backgroundColor: color }} />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
