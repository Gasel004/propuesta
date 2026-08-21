export type InterpolationPoint = {
  latitude: number;
  longitude: number;
  value: number;
};

function haversineKm(a: number, b: number, c: number, d: number): number {
  const earthRadius = 6371.0088;
  const latA = (a * Math.PI) / 180;
  const latB = (c * Math.PI) / 180;
  const deltaLat = ((c - a) * Math.PI) / 180;
  const deltaLon = ((d - b) * Math.PI) / 180;
  const value = Math.sin(deltaLat / 2) ** 2
    + Math.cos(latA) * Math.cos(latB) * Math.sin(deltaLon / 2) ** 2;
  return earthRadius * 2 * Math.asin(Math.sqrt(value));
}

export function idwEstimate(points: InterpolationPoint[], latitude: number, longitude: number, power = 2) {
  if (power <= 0) throw new Error('IDW power must be greater than zero');
  if (points.length === 0) return { value: null, stationCount: 0, nearestDistanceKm: null };
  let weightedTotal = 0;
  let weightTotal = 0;
  let nearestDistanceKm = Number.POSITIVE_INFINITY;
  for (const point of points) {
    const distance = haversineKm(latitude, longitude, point.latitude, point.longitude);
    nearestDistanceKm = Math.min(nearestDistanceKm, distance);
    if (distance < 0.001) {
      return { value: Number(point.value.toFixed(4)), stationCount: points.length, nearestDistanceKm: 0 };
    }
    const weight = 1 / distance ** power;
    weightedTotal += weight * point.value;
    weightTotal += weight;
  }
  return {
    value: Number((weightedTotal / weightTotal).toFixed(4)),
    stationCount: points.length,
    nearestDistanceKm: Number(nearestDistanceKm.toFixed(4)),
  };
}

