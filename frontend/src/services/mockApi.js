
export async function getRoutes(pointA, pointB) {
  if (!pointA || !pointB) {
    throw new Error('Выберите обе точки');
  }

  const middleLat = (pointA.lat + pointB.lat) / 2;
  const middleLng = (pointA.lng + pointB.lng) / 2;

  return {
    isDemo: true,

    shortest: {
      distance: 1000,
      duration: 12,
      risk: 65,
      coordinates: [
        [pointA.lat, pointA.lng],
        [middleLat, middleLng],
        [pointB.lat, pointB.lng]
      ]
    },

    safer: {
      distance: 1300,
      duration: 16,
      risk: 25,
      coordinates: [
        [pointA.lat, pointA.lng],
        [middleLat + 0.002, middleLng - 0.002],
        [pointB.lat, pointB.lng]
      ]
    }
  };
}
