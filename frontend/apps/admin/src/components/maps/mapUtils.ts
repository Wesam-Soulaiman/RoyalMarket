export type MapPoint = [latitude: number, longitude: number];

export function parseMapPoint(latitude: string, longitude: string): MapPoint | null {
  const parsedLatitude = Number(latitude);
  const parsedLongitude = Number(longitude);

  if (
    !Number.isFinite(parsedLatitude) ||
    !Number.isFinite(parsedLongitude) ||
    parsedLatitude < -90 ||
    parsedLatitude > 90 ||
    parsedLongitude < -180 ||
    parsedLongitude > 180
  ) {
    return null;
  }

  return [parsedLatitude, parsedLongitude];
}

export function googleMapsDirectionsUrl([latitude, longitude]: MapPoint): string {
  const destination = encodeURIComponent(`${latitude},${longitude}`);
  return `https://www.google.com/maps/dir/?api=1&destination=${destination}`;
}
