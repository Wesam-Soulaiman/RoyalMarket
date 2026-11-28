import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import LaunchRoundedIcon from '@mui/icons-material/LaunchRounded';
import LocationOnRoundedIcon from '@mui/icons-material/LocationOnRounded';
import MyLocationRoundedIcon from '@mui/icons-material/MyLocationRounded';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  IconButton,
  Stack,
  Typography,
} from '@mui/material';
import L from 'leaflet';
import markerIcon2xUrl from 'leaflet/dist/images/marker-icon-2x.png';
import markerIconUrl from 'leaflet/dist/images/marker-icon.png';
import markerShadowUrl from 'leaflet/dist/images/marker-shadow.png';
import { useEffect } from 'react';
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
  ZoomControl,
} from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import { mapTileProvider } from '@/components/maps/mapConfig';
import type { MapPoint } from '@/components/maps/mapUtils';
import { useMyLocationContext } from '@/contexts/MyLocationContext';

const locationIcon = L.icon({
  iconUrl: markerIconUrl,
  iconRetinaUrl: markerIcon2xUrl,
  shadowUrl: markerShadowUrl,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

interface LocationMapDialogProps {
  point: MapPoint;
  title: string;
  description: string;
  externalNavigationUrl: string;
  onClose: () => void;
}

function FitMapPoints({
  destination,
  current,
}: {
  destination: MapPoint;
  current: MapPoint | null;
}) {
  const map = useMap();

  useEffect(() => {
    if (!current) {
      map.setView(destination, 16);
      return;
    }
    map.fitBounds(L.latLngBounds([destination, current]), {
      padding: [64, 64],
      maxZoom: 16,
    });
  }, [current, destination, map]);

  return null;
}

export function LocationMapDialog({
  point,
  title,
  description,
  externalNavigationUrl,
  onClose,
}: LocationMapDialogProps) {
  const { t, i18n } = useTranslation(['delivery', 'common']);
  const isRtl = i18n.resolvedLanguage !== 'en';
  const { location, isLoading, error, requestLocation, clearLocationError } =
    useMyLocationContext();
  const currentPoint: MapPoint | null = location ? [location.latitude, location.longitude] : null;

  return (
    <Dialog fullScreen open onClose={onClose} aria-labelledby="delivery-location-map-title">
      <DialogContent sx={{ p: 0, position: 'relative', overflow: 'hidden' }}>
        <MapContainer
          center={point}
          zoom={16}
          zoomControl={false}
          scrollWheelZoom
          style={{ width: '100%', height: '100%' }}
        >
          <ZoomControl position={isRtl ? 'topleft' : 'topright'} />
          <TileLayer
            attribution={mapTileProvider.attribution}
            url={mapTileProvider.url}
            maxZoom={mapTileProvider.maxZoom}
          />
          <FitMapPoints destination={point} current={currentPoint} />
          <Marker position={point} icon={locationIcon}>
            <Popup>
              <Stack spacing={0.5}>
                <Typography sx={{ fontWeight: 800 }}>{title}</Typography>
                <Typography variant="body2" color="text.secondary">
                  {description}
                </Typography>
              </Stack>
            </Popup>
          </Marker>
          {currentPoint ? (
            <>
              <Polyline
                positions={[currentPoint, point]}
                pathOptions={{ color: '#22B3A4', dashArray: '8 10', opacity: 0.8, weight: 4 }}
              />
              <CircleMarker
                center={currentPoint}
                radius={10}
                pathOptions={{
                  color: '#FFFFFF',
                  fillColor: '#22B3A4',
                  fillOpacity: 1,
                  weight: 4,
                }}
              >
                <Popup>
                  <Typography sx={{ fontWeight: 800 }}>
                    {t('common:location.currentLocation')}
                  </Typography>
                </Popup>
              </CircleMarker>
            </>
          ) : null}
        </MapContainer>

        <Stack
          direction="row"
          spacing={1.5}
          sx={{
            position: 'absolute',
            zIndex: 1000,
            insetBlockStart: 16,
            insetInlineStart: 16,
            maxWidth: 'min(420px, calc(100% - 32px))',
            alignItems: 'center',
            p: 1.25,
            borderRadius: 3,
            bgcolor: 'background.paper',
            border: '1px solid',
            borderColor: 'divider',
            boxShadow: 6,
          }}
        >
          <Box
            sx={{
              width: 42,
              height: 42,
              borderRadius: 2.5,
              display: 'grid',
              placeItems: 'center',
              flexShrink: 0,
              bgcolor: 'primary.main',
              color: 'primary.contrastText',
            }}
          >
            <LocationOnRoundedIcon />
          </Box>
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography id="delivery-location-map-title" sx={{ fontWeight: 800 }} noWrap>
              {title}
            </Typography>
            <Typography variant="body2" color="text.secondary" noWrap>
              {description}
            </Typography>
          </Box>
          <IconButton aria-label={t('map.close')} onClick={onClose}>
            <CloseRoundedIcon />
          </IconButton>
        </Stack>
        {error ? (
          <Alert
            severity="warning"
            onClose={clearLocationError}
            sx={{
              position: 'absolute',
              zIndex: 1000,
              insetBlockEnd: 16,
              insetInlineStart: 16,
              maxWidth: 'min(440px, calc(100% - 32px))',
            }}
          >
            {t(`common:location.errors.${error}`)}
          </Alert>
        ) : null}
      </DialogContent>

      <DialogActions
        sx={{
          px: 2,
          py: 1.5,
          gap: 1,
          flexDirection: { xs: 'column', sm: 'row' },
          alignItems: { xs: 'stretch', sm: 'center' },
          justifyContent: 'space-between',
        }}
      >
        <Button
          onClick={requestLocation}
          disabled={isLoading}
          startIcon={
            isLoading ? <CircularProgress size={18} color="inherit" /> : <MyLocationRoundedIcon />
          }
        >
          {t(isLoading ? 'common:location.prepare' : 'common:location.actions.useMyLocation')}
        </Button>
        <Typography variant="body2" color="text.secondary">
          {t('map.openStreetMapAttribution')}
        </Typography>
        <Stack direction="row" spacing={1}>
          <Button onClick={onClose}>{t('map.close')}</Button>
          <Button
            component="a"
            href={externalNavigationUrl}
            target="_blank"
            rel="noreferrer"
            variant="contained"
            startIcon={<LaunchRoundedIcon />}
          >
            {t('map.openExternal')}
          </Button>
        </Stack>
      </DialogActions>
    </Dialog>
  );
}
