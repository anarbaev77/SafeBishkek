import demoHazards from '../../../Data/demo/demo_hazards.json';
import { isPublicHazard } from '../data/hazardCategories.js';
import { ApiError } from './ApiError.js';

// The control pair from issue #16 and the illustrative responses from API Contract v1.2.
const from = { lat: 42.875, lon: 74.6035, snapped_node_id: '101' };
const to = { lat: 42.856, lon: 74.595, snapped_node_id: '889' };
const place = { id: 'place_1', name: 'Площадь Ала-Тоо', category: 'square', lat: 42.8759, lon: 74.6036 };
const routeExample = {
  origin: from,
  destination: to,
  shortest: {
    distance_m: 2821.9, duration_sec: 2116, risk_score: 29.3, max_segment_risk: 62,
    risk_level: 'moderate', data_coverage: 0.68,
    geometry: { type: 'LineString', coordinates: [[74.6035, 42.875], [74.6, 42.865], [74.595, 42.856]] },
    warnings: ['Демо: показана сокращённая геометрия из примера контракта.'],
    summary: 'Кратчайший пешеходный маршрут'
  },
  safer: {
    distance_m: 2927.6, duration_sec: 2196, risk_score: 16.2, max_segment_risk: 38,
    risk_level: 'low', data_coverage: 0.74,
    geometry: { type: 'LineString', coordinates: [[74.6035, 42.875], [74.598, 42.866], [74.595, 42.856]] },
    warnings: ['Демо: риск и покрытие приведены для демонстрации интерфейса.'],
    summary: 'Маршрут с меньшим расчётным риском'
  },
  safer_unavailable_reason: null
};

function samePoint(a, b) {
  return a.lat === b.lat && a.lon === b.lon;
}

function unavailable() {
  throw new ApiError('SERVICE_UNAVAILABLE', 'Доступно после подключения API.', { status: 503 });
}

export const mockApi = {
  health: unavailable,
  getEnvironment: unavailable,
  reportHazard({ category, severity, description, location }, signal) {
  signal?.throwIfAborted();

  const now = new Date().toISOString();

  return {
    id: globalThis.crypto?.randomUUID?.() ??
  'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, char => {
    const random = Math.floor(Math.random() * 16);
    const value = char === 'x' ? random : (random & 0x3) | 0x8;
    return value.toString(16);
  }),
    category,
    severity,
    description,
    location,
    status: 'pending',
    source: 'demo',
    created_at: now,
    updated_at: now,
    expires_at: null
  };
},
  getModerationHazards: unavailable,
  moderateHazard: unavailable,

  getHazards(category, signal) {
    signal?.throwIfAborted();
    return { items: demoHazards.items.filter(hazard =>
      isPublicHazard(hazard) && (!category || hazard.category === category)
    ) };
  },

  searchPlaces(query, signal) {
    signal?.throwIfAborted();
    const term = query.trim().toLocaleLowerCase('ru');
    return { items: term && place.name.toLocaleLowerCase('ru').includes(term) ? [place] : [] };
  },

  getRoutes(origin, destination, signal) {
    signal?.throwIfAborted();
    if (samePoint(origin, destination)) {
      throw new ApiError('VALIDATION_ERROR', 'Выберите разные точки.', { status: 400 });
    }
    if (samePoint(origin, from) && samePoint(destination, to)) return routeExample;
    throw new ApiError('ROUTE_NOT_FOUND', 'Демо-маршрут доступен для контрольной пары.', { status: 404 });
  }
};

export function getDemoPoints() {
  return [{ lat: from.lat, lon: from.lon }, { lat: to.lat, lon: to.lon }];
}
