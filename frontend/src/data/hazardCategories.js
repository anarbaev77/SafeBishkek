export const hazardCategories = {
  sidewalk: { label: 'Проблемы с тротуарами', color: '#b45309' },
  ice: { label: 'Гололёд', color: '#0369a1' },
  air_quality: { label: 'Загрязнение воздуха', color: '#6d28d9' },
  lighting: { label: 'Недостаточное освещение', color: '#475569' },
  obstacle: { label: 'Препятствия', color: '#9f1239' }
};

export function isPublicHazard(hazard, now = Date.now()) {
  return hazard.status === 'approved' &&
    (hazard.expires_at === null || Date.parse(hazard.expires_at) > now);
}
