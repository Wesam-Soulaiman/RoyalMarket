import HomeRoundedIcon from '@mui/icons-material/HomeRounded';
import MyLocationRoundedIcon from '@mui/icons-material/MyLocationRounded';
import SaveRoundedIcon from '@mui/icons-material/SaveRounded';
import { Alert, Button, CircularProgress, MenuItem, TextField } from '@mui/material';
import {
  normalizeApiError,
  storefrontApi,
  type CustomerAddress,
  type StorefrontDeliveryZone,
} from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import { storefrontDefaultLocation, storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { AddressMapPicker, type MapPosition } from '@/components/AddressMapPicker';

interface AddressFormProps {
  initialAddress: CustomerAddress | null;
  zones: StorefrontDeliveryZone[];
  onSaved?: (address: CustomerAddress) => void;
}

export function AddressForm({ initialAddress, zones, onSaved }: AddressFormProps) {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const initialPosition: MapPosition = initialAddress
    ? [Number(initialAddress.latitude), Number(initialAddress.longitude)]
    : storefrontDefaultLocation;
  const [position, setPosition] = useState<MapPosition>(initialPosition);
  const [zoneId, setZoneId] = useState(initialAddress?.delivery_zone_id ?? zones[0]?.id ?? '');
  const [description, setDescription] = useState(initialAddress?.description ?? '');
  const [landmark, setLandmark] = useState(initialAddress?.floor_or_landmark ?? '');
  const [validationError, setValidationError] = useState('');
  const [locationError, setLocationError] = useState('');
  const [isLocating, setIsLocating] = useState(false);

  const saveMutation = useMutation({
    mutationFn: () =>
      storefrontApi.saveCustomerAddress(storefrontSlug, {
        delivery_zone_id: zoneId,
        latitude: position[0].toFixed(6),
        longitude: position[1].toFixed(6),
        description: description.trim(),
        floor_or_landmark: landmark.trim(),
      }),
    onSuccess: (address) => {
      queryClient.setQueryData(storefrontQueryKeys.customerAddress, address);
      onSaved?.(address);
    },
  });

  const locate = () => {
    setLocationError('');
    if (!navigator.geolocation) {
      setLocationError(t('address.locationUnsupported'));
      return;
    }
    setIsLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setPosition([coords.latitude, coords.longitude]);
        setIsLocating(false);
      },
      () => {
        setLocationError(t('address.locationFailed'));
        setIsLocating(false);
      },
      { enableHighAccuracy: true, timeout: 12_000, maximumAge: 30_000 },
    );
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    saveMutation.reset();
    if (!zoneId) {
      setValidationError(t('address.zoneRequired'));
      return;
    }
    if (!description.trim()) {
      setValidationError(t('address.descriptionRequired'));
      return;
    }
    setValidationError('');
    saveMutation.mutate();
  };

  const selectedZone = zones.find((zone) => zone.id === zoneId);
  const apiError = saveMutation.error ? normalizeApiError(saveMutation.error) : null;

  return (
    <form className="address-form" onSubmit={submit} noValidate>
      <div className="address-form__heading">
        <span>
          <HomeRoundedIcon />
        </span>
        <div>
          <h2>{t('address.title')}</h2>
          <p>{t('address.description')}</p>
        </div>
      </div>

      {!zones.length && <Alert severity="warning">{t('address.noZones')}</Alert>}
      {(validationError || locationError || apiError) && (
        <Alert severity="error">
          {validationError || locationError || t('address.saveFailed')}
        </Alert>
      )}

      <div className="address-form__map-wrap">
        <AddressMapPicker position={position} onChange={setPosition} />
        <Button
          type="button"
          variant="contained"
          color="secondary"
          startIcon={
            isLocating ? <CircularProgress size={18} color="inherit" /> : <MyLocationRoundedIcon />
          }
          onClick={locate}
          disabled={isLocating}
          className="address-form__locate"
        >
          {t('address.useMyLocation')}
        </Button>
      </div>

      <div className="address-form__fields">
        <TextField
          select
          fullWidth
          label={t('address.zone')}
          value={zoneId}
          onChange={(event) => setZoneId(event.target.value)}
          disabled={!zones.length}
        >
          {zones.map((zone) => (
            <MenuItem key={zone.id} value={zone.id}>
              {language === 'en' ? zone.name_en : zone.name_ar}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          fullWidth
          label={t('address.addressDescription')}
          placeholder={t('address.addressPlaceholder')}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          slotProps={{ htmlInput: { maxLength: 500 } }}
        />
        <TextField
          fullWidth
          label={t('address.landmark')}
          placeholder={t('address.landmarkPlaceholder')}
          value={landmark}
          onChange={(event) => setLandmark(event.target.value)}
          slotProps={{ htmlInput: { maxLength: 250 } }}
        />
      </div>

      {selectedZone && (
        <div className="address-zone-note">
          <strong>{language === 'en' ? selectedZone.name_en : selectedZone.name_ar}</strong>
          <span>{t('address.zonePricingShownAtCheckout')}</span>
        </div>
      )}

      <div className="address-form__coordinates" dir="ltr">
        <span>{position[0].toFixed(6)}</span>
        <span>{position[1].toFixed(6)}</span>
      </div>
      <Button
        type="submit"
        variant="contained"
        size="large"
        startIcon={
          saveMutation.isPending ? (
            <CircularProgress size={19} color="inherit" />
          ) : (
            <SaveRoundedIcon />
          )
        }
        disabled={saveMutation.isPending || !zones.length}
      >
        {initialAddress ? t('address.update') : t('address.save')}
      </Button>
    </form>
  );
}
