import { ApiError } from './ApiError.js';

const configuredUrl = import.meta.env.VITE_API_URL?.trim();
const baseUrl = configuredUrl?.trim().replace(/\/+$/, '');
export const isDemo = !configuredUrl;

async function request(path, { query, method = 'GET', body, signal, token } = {}) {
  const suffix = query ? '?' + new URLSearchParams(query) : '';
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = 'Bearer ' + token;

  let response;
  try {
    response = await fetch(baseUrl + path + suffix, {
      method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body)
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('NETWORK_ERROR', 'Не удалось связаться с сервером.');
  }

  const payload = await response.json().catch(error => {
    if (error.name === 'AbortError') throw error;
    return null;
  });
  if (!response.ok) {
    const { code, message, details, request_id } = payload?.error ?? {};
    throw new ApiError(code ?? 'HTTP_ERROR', message ?? 'Ошибка сервера.', {
      status: response.status, details, requestId: request_id
    });
  }
  if (payload === null) {
    throw new ApiError('INVALID_RESPONSE', 'Сервер вернул некорректный ответ.');
  }
  return payload;
}

const httpApi = {
  health: signal => request('/health', { signal }),
  searchPlaces: (query, signal, limit = 10) =>
    request('/places/search', { query: { query: query.trim(), limit }, signal }),
  getRoutes: (from, to, signal) => request('/routes', {
    query: { from_lat: from.lat, from_lon: from.lon, to_lat: to.lat, to_lon: to.lon },
    signal
  }),
  getHazards: (category, signal) =>
    request('/hazards', { query: category ? { category } : undefined, signal }),
  reportHazard: ({ category, severity, description, location }, signal) =>
    request('/hazards', {
      method: 'POST', body: { category, severity, description, location }, signal
    }),
  getModerationHazards: (token, status = 'pending', signal) =>
    request('/moderation/hazards', { query: { status }, token, signal }),
  moderateHazard: (id, { status, expires_at }, token, signal) =>
    request('/hazards/' + encodeURIComponent(id) + '/moderate', {
      method: 'PATCH', body: { status, expires_at }, token, signal
    }),
  getEnvironment: signal => request('/environment', { signal })
};

export const api = configuredUrl ? httpApi : Object.fromEntries(
  Object.keys(httpApi).map(method => [method, async (...args) => {
    const { mockApi } = await import('./mockApi.js');
    return mockApi[method](...args);
  }])
);

export async function getDemoPoints() {
  if (configuredUrl) return null;
  const demo = await import('./mockApi.js');
  return demo.getDemoPoints();
}
