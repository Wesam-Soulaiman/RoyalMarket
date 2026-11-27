import AddRoundedIcon from '@mui/icons-material/AddRounded';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControlLabel,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  Pagination,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { normalizeApiError, procurementApi, type Supplier } from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import SupplierFormDialog from '@/features/procurement/SupplierFormDialog';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;

export default function SuppliersPage() {
  const { t, i18n } = useTranslation('suppliers');
  const { data: user } = useCurrentUser();
  const queryClient = useQueryClient();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'suppliers.manage');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formTarget, setFormTarget] = useState<Supplier | 'new' | null>(null);

  const queryKey = ['procurement', organizationId, 'suppliers'] as const;
  const query = useQuery({
    queryKey: [...queryKey, page, deferredSearch, showInactive],
    queryFn: () =>
      procurementApi.getSuppliers(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(!showInactive ? { is_active: true } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const suppliers = query.data?.results ?? [];
  const total = query.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const statusMutation = useMutation({
    mutationFn: ({ supplier, active }: { supplier: Supplier; active: boolean }) =>
      procurementApi.setSupplierActive(organizationId, supplier.id, active),
    onSuccess: async (_supplier, variables) => {
      await queryClient.invalidateQueries({ queryKey });
      toast.success(t(variables.active ? 'activateSuccess' : 'deactivateSuccess'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('statusError')),
  });

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{ alignItems: { md: 'flex-start' }, justifyContent: 'space-between' }}
      >
        <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
          <Box
            sx={{
              width: 52,
              height: 52,
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              bgcolor: (theme) => alpha(theme.palette.primary.main, 0.12),
              color: 'primary.main',
            }}
          >
            <BusinessOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        {canManage ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setFormTarget('new')}
          >
            {t('addSupplier')}
          </Button>
        ) : null}
      </Stack>

      {!canManage ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Card sx={{ position: 'relative' }}>
        {query.isFetching && !query.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
              <TextField
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}
                placeholder={t('searchPlaceholder')}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <SearchRoundedIcon fontSize="small" />
                      </InputAdornment>
                    ),
                  },
                }}
                sx={{ flex: 1 }}
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={showInactive}
                    onChange={(event) => {
                      setShowInactive(event.target.checked);
                      setPage(1);
                    }}
                  />
                }
                label={t('showInactive')}
                sx={{ m: 0 }}
              />
            </Stack>

            {query.isLoading ? <SupplierSkeleton /> : null}
            {query.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void query.refetch()}>
                    {t('retry')}
                  </Button>
                }
              >
                {t('loadError')}
              </Alert>
            ) : null}
            {query.isSuccess && total === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <BusinessOutlinedIcon color="primary" sx={{ fontSize: 52 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : null}

            <Grid container spacing={2}>
              {suppliers.map((supplier) => {
                const name = isArabic ? supplier.name_ar : supplier.name_en;
                const address = isArabic
                  ? supplier.address_ar || supplier.address_en
                  : supplier.address_en || supplier.address_ar;
                return (
                  <Grid key={supplier.id} size={{ xs: 12, md: 6, xl: 4 }}>
                    <Card
                      variant="outlined"
                      sx={{
                        height: '100%',
                        opacity: supplier.is_active ? 1 : 0.65,
                        '&:hover': { borderColor: 'primary.main' },
                      }}
                    >
                      <CardContent>
                        <Stack spacing={1.5}>
                          <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
                            <Box sx={{ flex: 1, minWidth: 0 }}>
                              <Typography variant="h6" noWrap>
                                {name}
                              </Typography>
                              <Typography variant="body2" color="text.secondary" noWrap>
                                {supplier.contact_name || t('noContact')}
                              </Typography>
                            </Box>
                            {canManage ? (
                              <Stack direction="row" spacing={0.25}>
                                <Tooltip title={t('edit')}>
                                  <IconButton size="small" onClick={() => setFormTarget(supplier)}>
                                    <EditOutlinedIcon fontSize="small" />
                                  </IconButton>
                                </Tooltip>
                                <Tooltip title={t(supplier.is_active ? 'deactivate' : 'activate')}>
                                  <IconButton
                                    size="small"
                                    onClick={() =>
                                      statusMutation.mutate({
                                        supplier,
                                        active: !supplier.is_active,
                                      })
                                    }
                                  >
                                    {supplier.is_active ? (
                                      <VisibilityOffOutlinedIcon fontSize="small" />
                                    ) : (
                                      <VisibilityOutlinedIcon fontSize="small" />
                                    )}
                                  </IconButton>
                                </Tooltip>
                              </Stack>
                            ) : null}
                          </Stack>
                          <Stack direction="row" spacing={0.75} sx={{ flexWrap: 'wrap', gap: 0.5 }}>
                            {supplier.phone_number ? (
                              <Chip size="small" label={supplier.phone_number} variant="outlined" />
                            ) : null}
                            {!supplier.is_active ? (
                              <Chip size="small" label={t('inactive')} />
                            ) : null}
                          </Stack>
                          {address ? (
                            <Typography variant="body2" color="text.secondary" noWrap>
                              {address}
                            </Typography>
                          ) : null}
                          <Box
                            sx={{
                              p: 1.25,
                              borderRadius: 2,
                              bgcolor: (theme) => alpha(theme.palette.warning.main, 0.08),
                            }}
                          >
                            <Typography variant="caption" color="text.secondary">
                              {t('outstanding')}
                            </Typography>
                            <Typography variant="h6" color="warning.dark">
                              {formatUsd(supplier.outstanding_usd, isArabic ? 'ar-SY' : 'en-US')}
                            </Typography>
                          </Box>
                        </Stack>
                      </CardContent>
                    </Card>
                  </Grid>
                );
              })}
            </Grid>

            {total > PAGE_SIZE ? (
              <Pagination
                page={page}
                count={pageCount}
                color="primary"
                onChange={(_event, nextPage) => setPage(nextPage)}
                sx={{ alignSelf: 'center' }}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {formTarget ? (
        <SupplierFormDialog
          organizationId={organizationId}
          {...(formTarget === 'new' ? {} : { supplier: formTarget })}
          onClose={() => setFormTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function SupplierSkeleton() {
  return (
    <Grid container spacing={2} aria-hidden>
      {[1, 2, 3, 4, 5, 6].map((item) => (
        <Grid key={item} size={{ xs: 12, md: 6, xl: 4 }}>
          <Skeleton height={210} borderRadius={16} />
        </Grid>
      ))}
    </Grid>
  );
}

function formatUsd(value: string, language: string): string {
  return new Intl.NumberFormat(language, {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  }).format(Number(value));
}
