import LocationOnOutlinedIcon from '@mui/icons-material/LocationOnOutlined';
import OpenInNewRoundedIcon from '@mui/icons-material/OpenInNewRounded';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import WhatsAppIcon from '@mui/icons-material/WhatsApp';
import {
  Alert,
  Avatar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  Pagination,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { ordersApi } from '@royalmarket/api-client';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';

import { formatSyp } from '@/features/orders/orderUtils';

const PAGE_SIZE = 20;

export default function CustomersPanel({ organizationId }: { organizationId: string }) {
  const { t, i18n } = useTranslation('orders');
  const language = i18n.resolvedLanguage === 'en' ? 'en-US' : 'ar-SY';
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const query = useQuery({
    queryKey: ['orders', organizationId, 'customers', page, deferredSearch],
    queryFn: () =>
      ordersApi.getCustomers(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const customers = query.data?.results ?? [];
  const total = query.data?.count ?? 0;

  return (
    <CardContent sx={{ position: 'relative' }}>
      {query.isFetching && !query.isLoading ? (
        <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
      ) : null}
      <Stack spacing={2.25}>
        <TextField
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }}
          placeholder={t('customers.searchPlaceholder')}
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <SearchRoundedIcon fontSize="small" />
                </InputAdornment>
              ),
            },
          }}
        />
        {query.isLoading ? <CustomersSkeleton /> : null}
        {query.isError ? (
          <Alert
            severity="error"
            action={<Button onClick={() => void query.refetch()}>{t('retry')}</Button>}
          >
            {t('customers.loadError')}
          </Alert>
        ) : null}
        {query.isSuccess && total === 0 ? (
          <Stack sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
            <Typography variant="h5">{t('customers.emptyTitle')}</Typography>
            <Typography color="text.secondary">{t('customers.emptyDescription')}</Typography>
          </Stack>
        ) : null}
        <Grid container spacing={1.5}>
          {customers.map((customer) => {
            const zoneName = customer.address
              ? isArabic
                ? customer.address.delivery_zone_name_ar
                : customer.address.delivery_zone_name_en
              : '';
            return (
              <Grid key={customer.id} size={{ xs: 12, lg: 6 }}>
                <Card variant="outlined" sx={{ height: '100%' }}>
                  <CardContent>
                    <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
                      <Avatar sx={{ bgcolor: 'primary.main' }}>
                        {(customer.full_name || customer.phone_number).slice(0, 2).toUpperCase()}
                      </Avatar>
                      <Box sx={{ minWidth: 0, flex: 1 }}>
                        <Stack
                          direction="row"
                          spacing={1}
                          sx={{ alignItems: 'center', flexWrap: 'wrap' }}
                        >
                          <Typography variant="h6" noWrap>
                            {customer.full_name || customer.phone_number}
                          </Typography>
                          <Chip
                            size="small"
                            color={customer.is_active ? 'success' : 'default'}
                            label={t(
                              customer.is_active ? 'customers.active' : 'customers.inactive',
                            )}
                          />
                        </Stack>
                        <Typography variant="body2" color="text.secondary">
                          {customer.phone_number}
                        </Typography>
                      </Box>
                      <Tooltip title={t('customers.whatsapp')}>
                        <IconButton
                          size="small"
                          color="success"
                          onClick={() =>
                            window.open(
                              `https://wa.me/${customer.phone_number.replace(/\D/g, '')}`,
                              '_blank',
                              'noopener,noreferrer',
                            )
                          }
                        >
                          <WhatsAppIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </Stack>

                    <Grid container spacing={1.5} sx={{ mt: 1 }}>
                      <Metric label={t('customers.orders')} value={String(customer.order_count)} />
                      <Metric
                        label={t('customers.totalSpent')}
                        value={formatSyp(customer.total_spent_syp, language, t('syp'))}
                      />
                    </Grid>

                    <Box
                      sx={{
                        mt: 2,
                        p: 1.5,
                        borderRadius: 2.5,
                        bgcolor: (theme) => alpha(theme.palette.primary.main, 0.06),
                      }}
                    >
                      {customer.address ? (
                        <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
                          <LocationOnOutlinedIcon color="primary" fontSize="small" />
                          <Box sx={{ minWidth: 0, flex: 1 }}>
                            <Typography variant="subtitle2">{zoneName}</Typography>
                            <Typography variant="body2" color="text.secondary">
                              {customer.address.description}
                              {customer.address.floor_or_landmark
                                ? ` · ${customer.address.floor_or_landmark}`
                                : ''}
                            </Typography>
                          </Box>
                          <Tooltip title={t('customers.openMap')}>
                            <IconButton
                              size="small"
                              onClick={() =>
                                window.open(
                                  `https://www.google.com/maps?q=${customer.address?.latitude},${customer.address?.longitude}`,
                                  '_blank',
                                  'noopener,noreferrer',
                                )
                              }
                            >
                              <OpenInNewRoundedIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        </Stack>
                      ) : (
                        <Typography variant="body2" color="warning.main">
                          {t('customers.noAddress')}
                        </Typography>
                      )}
                    </Box>
                  </CardContent>
                </Card>
              </Grid>
            );
          })}
        </Grid>
        {total > PAGE_SIZE ? (
          <Pagination
            page={page}
            count={Math.max(1, Math.ceil(total / PAGE_SIZE))}
            color="primary"
            onChange={(_event, nextPage) => setPage(nextPage)}
            sx={{ alignSelf: 'center' }}
          />
        ) : null}
      </Stack>
    </CardContent>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Grid size={{ xs: 6 }}>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="subtitle1">{value}</Typography>
    </Grid>
  );
}

function CustomersSkeleton() {
  return (
    <Grid container spacing={1.5} aria-label="loading">
      {[0, 1, 2, 3].map((item) => (
        <Grid key={item} size={{ xs: 12, lg: 6 }}>
          <Card variant="outlined">
            <CardContent>
              <Stack direction="row" spacing={1.5}>
                <Skeleton circle width={42} height={42} />
                <Box sx={{ flex: 1 }}>
                  <Skeleton width="55%" height={25} />
                  <Skeleton width="35%" />
                </Box>
              </Stack>
              <Skeleton height={72} style={{ marginTop: 16 }} />
            </CardContent>
          </Card>
        </Grid>
      ))}
    </Grid>
  );
}
