import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import LaunchRoundedIcon from '@mui/icons-material/LaunchRounded';
import LocationOnRoundedIcon from '@mui/icons-material/LocationOnRounded';
import {
  Box,
  Button,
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
import { MapContainer, Marker, Popup, TileLayer, useMap, ZoomControl } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import { mapTileProvider } from '@/components/maps/mapConfig';
import type { MapPoint } from '@/components/maps/mapUtils';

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

function RecenterMap({ point }: { point: MapPoint }) {
  const map = useMap();

  useEffect(() => {
    map.setView(point, map.getZoom());
  }, [map, point]);

  return null;
}

export function LocationMapDialog({
  point,
  title,
  description,
  externalNavigationUrl,
  onClose,
}: LocationMapDialogProps) {
  const { t, i18n } = useTranslation('delivery');
  const isRtl = i18n.resolvedLanguage !== 'en';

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
          <RecenterMap point={point} />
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
      </DialogContent>

      <DialogActions sx={{ px: 2, py: 1.5, justifyContent: 'space-between' }}>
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
