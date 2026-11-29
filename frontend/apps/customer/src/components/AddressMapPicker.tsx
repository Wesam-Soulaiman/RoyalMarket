import LocationOnRoundedIcon from '@mui/icons-material/LocationOnRounded';
import L, { type LeafletMouseEvent, type Marker as LeafletMarker } from 'leaflet';
import markerIcon2xUrl from 'leaflet/dist/images/marker-icon-2x.png';
import markerIconUrl from 'leaflet/dist/images/marker-icon.png';
import markerShadowUrl from 'leaflet/dist/images/marker-shadow.png';
import { useEffect, useRef } from 'react';
import { MapContainer, Marker, TileLayer, useMap, useMapEvents, ZoomControl } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import { mapTileProvider } from '@/app/config';

export type MapPosition = [number, number];

const homeIcon = L.icon({
  iconUrl: markerIconUrl,
  iconRetinaUrl: markerIcon2xUrl,
  shadowUrl: markerShadowUrl,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  shadowSize: [41, 41],
});

interface AddressMapPickerProps {
  position: MapPosition;
  onChange: (position: MapPosition) => void;
}

function MapInteraction({ position, onChange }: AddressMapPickerProps) {
  const map = useMap();
  const previousPosition = useRef<MapPosition>(position);

  useMapEvents({
    click(event: LeafletMouseEvent) {
      onChange([event.latlng.lat, event.latlng.lng]);
    },
  });

  useEffect(() => {
    const previous = previousPosition.current;
    if (previous[0] !== position[0] || previous[1] !== position[1]) {
      map.flyTo(position, Math.max(map.getZoom(), 16), { duration: 0.6 });
      previousPosition.current = position;
    }
  }, [map, position]);

  return null;
}

export function AddressMapPicker({ position, onChange }: AddressMapPickerProps) {
  const { t, i18n } = useTranslation();
  const markerRef = useRef<LeafletMarker | null>(null);
  const isRtl = i18n.resolvedLanguage !== 'en';

  return (
    <div className="address-map">
      <MapContainer
        center={position}
        zoom={16}
        zoomControl={false}
        scrollWheelZoom
        className="address-map__canvas"
      >
        <ZoomControl position={isRtl ? 'topleft' : 'topright'} />
        <TileLayer
          attribution={mapTileProvider.attribution}
          url={mapTileProvider.url}
          maxZoom={mapTileProvider.maxZoom}
        />
        <MapInteraction position={position} onChange={onChange} />
        <Marker
          draggable
          position={position}
          icon={homeIcon}
          ref={markerRef}
          eventHandlers={{
            dragend: () => {
              const marker = markerRef.current;
              if (!marker) return;
              const point = marker.getLatLng();
              onChange([point.lat, point.lng]);
            },
          }}
        />
      </MapContainer>
      <div className="address-map__hint">
        <LocationOnRoundedIcon />
        <span>{t('address.mapHint')}</span>
      </div>
    </div>
  );
}
