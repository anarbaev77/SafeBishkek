
const common = {
  source_type: 'demo',
  status: 'confirmed',
  active: true,
  blocking: false,
  observed_at: '2026-12-14T12:00:00+06:00',
  expires_at: '2026-12-15T12:00:00+06:00',
  edge_id: null
};

export const hazards = [
  {
    ...common,
    id: 'D01',
    category: 'ICE',
    latitude: 42.8762,
    longitude: 74.6031,
    severity: 1,
    description: 'Условный гололёд'
  },
  {
    ...common,
    id: 'D02',
    category: 'SNOW',
    latitude: 42.8754,
    longitude: 74.605,
    severity: 2,
    description: 'Условный снежный вал'
  },
  {
    ...common,
    id: 'D03',
    category: 'SIDEWALK',
    latitude: 42.8741,
    longitude: 74.607,
    severity: 3,
    description: 'Условная яма или препятствие'
  },
  {
    ...common,
    id: 'D04',
    category: 'LIGHTING',
    latitude: 42.8732,
    longitude: 74.609,
    severity: 1,
    description: 'Условный неосвещённый участок'
  },
  {
    ...common,
    id: 'D05',
    category: 'ICE',
    latitude: 42.8723,
    longitude: 74.611,
    severity: 2,
    description: 'Условный гололёд'
  },
  {
    ...common,
    id: 'D06',
    category: 'SNOW',
    latitude: 42.8715,
    longitude: 74.605,
    severity: 3,
    description: 'Условный снежный вал'
  },
  {
    ...common,
    id: 'D07',
    category: 'SIDEWALK',
    latitude: 42.8705,
    longitude: 74.607,
    severity: 1,
    description: 'Условная яма или препятствие'
  },
  {
    ...common,
    id: 'D08',
    category: 'LIGHTING',
    latitude: 42.8695,
    longitude: 74.609,
    severity: 2,
    description: 'Условный неосвещённый участок'
  },
  {
    ...common,
    id: 'D09',
    category: 'ICE',
    latitude: 42.878,
    longitude: 74.602,
    severity: 3,
    description: 'Условный гололёд'
  },
  {
    ...common,
    id: 'D10',
    category: 'SNOW',
    latitude: 42.879,
    longitude: 74.605,
    severity: 1,
    description: 'Условный снежный вал'
  },
  {
    ...common,
    id: 'D11',
    category: 'SIDEWALK',
    latitude: 42.88,
    longitude: 74.608,
    severity: 2,
    description: 'Условная яма или препятствие'
  },
  {
    ...common,
    id: 'D12',
    category: 'LIGHTING',
    latitude: 42.881,
    longitude: 74.611,
    severity: 3,
    description: 'Условный неосвещённый участок'
  },
  {
    ...common,
    id: 'D13',
    category: 'ICE',
    latitude: 42.877,
    longitude: 74.614,
    severity: 1,
    description: 'Условный гололёд'
  },
  {
    ...common,
    id: 'D14',
    category: 'SNOW',
    latitude: 42.874,
    longitude: 74.614,
    severity: 2,
    description: 'Условный снежный вал'
  },
  {
    ...common,
    id: 'D15',
    category: 'SIDEWALK',
    latitude: 42.871,
    longitude: 74.614,
    severity: 3,
    description: 'Условная яма или препятствие'
  },
  {
    ...common,
    id: 'D16',
    category: 'LIGHTING',
    latitude: 42.876,
    longitude: 74.61,
    severity: 1,
    description: 'Условный неосвещённый участок',
    status: 'pending'
  }
];
