import { hazardGlyphs } from './hazardAppearance.js';
import { hazardCategories } from '../data/hazardCategories.js';

export default function HazardFilter({ selected, onChange }) {
  return (
    <details className="layer-details" open>
      <summary>Опасности на карте</summary>
      <fieldset className="hazard-filter" aria-label="Категории опасностей">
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
              <span className="legend-dot" style={{ backgroundColor: color }} aria-hidden="true">{hazardGlyphs[category]}</span>
              {label}
            </label>
          ))}
        </div>
      </fieldset>
    </details>
  );
}
