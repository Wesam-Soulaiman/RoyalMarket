import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CurrencyExchangeRoundedIcon from '@mui/icons-material/CurrencyExchangeRounded';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import LocalShippingOutlinedIcon from '@mui/icons-material/LocalShippingOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  IconButton,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  normalizeApiError,
  ordersApi,
  type DeliveryZone,
  type DeliveryZoneWritePayload,
  type EmployeeMembership,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { hasPermission } from '@/store/organizationStore';

export default function OrderSettingsPanel({
  organizationId,
  membership,
}: {
  organizationId: string;
  membership: EmployeeMembership | null;
}) {
  const { t, i18n } = useTranslation('orders');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const canManageZones = hasPermission(membership, 'orders.edit');
  const canChangeRate = hasPermission(membership, 'products.change_price');
  const [zoneTarget, setZoneTarget] = useState<DeliveryZone | 'new' | null>(null);
  const rootKey = ['orders', organizationId, 'settings'] as const;
  const rateQuery = useQuery({
    queryKey: [...rootKey, 'rate'],
    queryFn: () => ordersApi.getExchangeRate(organizationId),
    enabled: Boolean(organizationId),
  });
  const zonesQuery = useQuery({
    queryKey: [...rootKey, 'zones'],
    queryFn: () => ordersApi.getZones(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId),
  });

  return (
    <CardContent>
      <Stack spacing={3}>
        <ExchangeRateCard
          key={rateQuery.data?.id ?? 'empty-rate'}
          organizationId={organizationId}
          initialValue={rateQuery.data?.usd_to_syp ?? ''}
          loading={rateQuery.isLoading}
          canChange={canChangeRate}
          rootKey={rootKey}
        />

        <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
          <Box>
            <Typography variant="h5">{t('settings.zonesTitle')}</Typography>
            <Typography variant="body2" color="text.secondary">
              {t('settings.zonesDescription')}
            </Typography>
          </Box>
          {canManageZones ? (
            <Button
              variant="contained"
              startIcon={<AddRoundedIcon />}
              onClick={() => setZoneTarget('new')}
            >
              {t('settings.addZone')}
            </Button>
          ) : null}
        </Stack>

        {zonesQuery.isLoading ? (
          <Grid container spacing={1.5}>
            {[0, 1].map((item) => (
              <Grid key={item} size={{ xs: 12, md: 6 }}>
                <Skeleton height={150} />
              </Grid>
            ))}
          </Grid>
        ) : null}
        {zonesQuery.isError ? <Alert severity="error">{t('settings.loadError')}</Alert> : null}
        <Grid container spacing={1.5}>
          {(zonesQuery.data?.results ?? []).map((zone) => (
            <Grid key={zone.id} size={{ xs: 12, md: 6 }}>
              <Card variant="outlined" sx={{ height: '100%' }}>
                <CardContent>
                  <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
                    <Box
                      sx={{
                        width: 42,
                        height: 42,
                        borderRadius: 2.5,
                        display: 'grid',
                        placeItems: 'center',
                        bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                        color: 'primary.main',
                      }}
                    >
                      <LocalShippingOutlinedIcon fontSize="small" />
                    </Box>
                    <Box sx={{ minWidth: 0, flex: 1 }}>
                      <Typography variant="h6">{isArabic ? zone.name_ar : zone.name_en}</Typography>
                      <Typography variant="body2" color="text.secondary">
                        {t('settings.deliveryFeeValue', { value: zone.delivery_fee_syp })}
                      </Typography>
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ display: 'block' }}
                      >
                        {t('settings.minimumValue', {
                          value: zone.minimum_order_syp ?? t('settings.none'),
                        })}
                      </Typography>
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ display: 'block' }}
                      >
                        {t('settings.freeThresholdValue', {
                          value: zone.free_delivery_threshold_syp ?? t('settings.none'),
                        })}
                      </Typography>
                    </Box>
                    {canManageZones ? (
                      <Tooltip title={t('edit')}>
                        <IconButton size="small" onClick={() => setZoneTarget(zone)}>
                          <EditOutlinedIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    ) : null}
                  </Stack>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Stack>

      {zoneTarget ? (
        <ZoneFormDialog
          organizationId={organizationId}
          {...(zoneTarget === 'new' ? {} : { zone: zoneTarget })}
          rootKey={rootKey}
          onClose={() => setZoneTarget(null)}
        />
      ) : null}
    </CardContent>
  );
}

function ExchangeRateCard({
  organizationId,
  initialValue,
  loading,
  canChange,
  rootKey,
}: {
  organizationId: string;
  initialValue: string;
  loading: boolean;
  canChange: boolean;
  rootKey: readonly string[];
}) {
  const { t } = useTranslation('orders');
  const queryClient = useQueryClient();
  const [value, setValue] = useState(initialValue);
  const mutation = useMutation({
    mutationFn: () => ordersApi.setExchangeRate(organizationId, value.trim()),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(t('settings.rateSuccess'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('settings.rateError')),
  });
  return (
    <Card variant="outlined">
      <CardContent>
        <Grid container spacing={2} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 6 }}>
            <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
              <Box
                sx={{
                  width: 46,
                  height: 46,
                  borderRadius: 2.5,
                  display: 'grid',
                  placeItems: 'center',
                  bgcolor: (theme) => alpha(theme.palette.success.main, 0.1),
                  color: 'success.main',
                }}
              >
                <CurrencyExchangeRoundedIcon />
              </Box>
              <Box>
                <Typography variant="h5">{t('settings.rateTitle')}</Typography>
                <Typography variant="body2" color="text.secondary">
                  {t('settings.rateDescription')}
                </Typography>
              </Box>
            </Stack>
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            {loading ? (
              <Skeleton height={52} />
            ) : (
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
                <TextField
                  type="number"
                  label={t('settings.usdToSyp')}
                  value={value}
                  onChange={(event) => setValue(event.target.value)}
                  disabled={!canChange || mutation.isPending}
                  slotProps={{ htmlInput: { min: 0.0001, step: 0.0001 } }}
                />
                {canChange ? (
                  <Button
                    variant="contained"
                    onClick={() => mutation.mutate()}
                    disabled={mutation.isPending || Number(value) <= 0}
                    sx={{ minWidth: 120 }}
                  >
                    {t(mutation.isPending ? 'saving' : 'save')}
                  </Button>
                ) : null}
              </Stack>
            )}
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  );
}

function ZoneFormDialog({
  organizationId,
  zone,
  rootKey,
  onClose,
}: {
  organizationId: string;
  zone?: DeliveryZone;
  rootKey: readonly string[];
  onClose: () => void;
}) {
  const { t } = useTranslation('orders');
  const queryClient = useQueryClient();
  const [nameAr, setNameAr] = useState(zone?.name_ar ?? '');
  const [nameEn, setNameEn] = useState(zone?.name_en ?? '');
  const [fee, setFee] = useState(zone?.delivery_fee_syp ?? '0');
  const [minimum, setMinimum] = useState(zone?.minimum_order_syp ?? '');
  const [freeThreshold, setFreeThreshold] = useState(zone?.free_delivery_threshold_syp ?? '');
  const [active, setActive] = useState(zone?.is_active ?? true);
  const mutation = useMutation({
    mutationFn: () => {
      const payload: DeliveryZoneWritePayload = {
        name_ar: nameAr.trim(),
        name_en: nameEn.trim(),
        delivery_fee_syp: fee || '0',
        minimum_order_syp: minimum ? minimum : null,
        free_delivery_threshold_syp: freeThreshold ? freeThreshold : null,
        is_active: active,
      };
      return zone
        ? ordersApi.updateZone(organizationId, zone.id, payload)
        : ordersApi.createZone(organizationId, payload);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(t(zone ? 'settings.zoneUpdateSuccess' : 'settings.zoneCreateSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('settings.zoneError')),
  });
  const valid =
    nameAr.trim() &&
    nameEn.trim() &&
    Number(fee) >= 0 &&
    (!minimum || Number(minimum) >= 0) &&
    (!freeThreshold || Number(freeThreshold) >= 0);
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t(zone ? 'settings.editZone' : 'settings.addZone')}</DialogTitle>
      <DialogContent>
        <Grid container spacing={2} sx={{ pt: 1 }}>
          <Grid size={{ xs: 12, sm: 6 }}>
            <TextField
              label={t('settings.nameAr')}
              value={nameAr}
              onChange={(event) => setNameAr(event.target.value)}
              required
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6 }}>
            <TextField
              label={t('settings.nameEn')}
              value={nameEn}
              onChange={(event) => setNameEn(event.target.value)}
              required
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField
              type="number"
              label={t('settings.deliveryFee')}
              value={fee}
              onChange={(event) => setFee(event.target.value)}
              required
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField
              type="number"
              label={t('settings.minimumOrder')}
              value={minimum}
              onChange={(event) => setMinimum(event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField
              type="number"
              label={t('settings.freeThreshold')}
              value={freeThreshold}
              onChange={(event) => setFreeThreshold(event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12 }}>
            <FormControlLabel
              control={
                <Checkbox checked={active} onChange={(event) => setActive(event.target.checked)} />
              }
              label={t('settings.active')}
            />
          </Grid>
        </Grid>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !valid}
        >
          {t(mutation.isPending ? 'saving' : 'save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
