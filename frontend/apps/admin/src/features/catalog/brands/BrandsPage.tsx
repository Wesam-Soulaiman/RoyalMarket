import AddRoundedIcon from '@mui/icons-material/AddRounded';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  FormControlLabel,
  IconButton,
  InputAdornment,
  LinearProgress,
  Pagination,
  Paper,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { catalogApi, normalizeApiError, type Brand } from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import BrandFormDialog from '@/features/catalog/brands/BrandFormDialog';
import {
  BRAND_PAGE_SIZE,
  brandListQueryKey,
  brandQueryKey,
  getBrandInitials,
  getBrandPageCount,
} from '@/features/catalog/brands/brandList';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

export default function BrandsPage() {
  const { t, i18n } = useTranslation('brands');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'catalog.manage');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formBrand, setFormBrand] = useState<Brand | null | 'new'>(null);
  const [statusTarget, setStatusTarget] = useState<Brand | null>(null);

  const brandQuery = useQuery({
    queryKey: brandListQueryKey(organizationId, page, deferredSearch, showInactive),
    queryFn: () =>
      catalogApi.getBrands(organizationId, {
        page,
        page_size: BRAND_PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(!showInactive ? { is_active: true } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });

  const brands = brandQuery.data?.results ?? [];
  const totalCount = brandQuery.data?.count ?? 0;
  const pageCount = getBrandPageCount(totalCount);
  const hasFilters = Boolean(deferredSearch.trim()) || showInactive;

  const statusMutation = useMutation({
    mutationFn: ({ brand, isActive }: { brand: Brand; isActive: boolean }) =>
      catalogApi.setBrandActive(organizationId, brand.id, isActive),
    onSuccess: async (_brand, variables) => {
      if (!variables.isActive && !showInactive && brands.length === 1 && page > 1) {
        setPage((current) => Math.max(1, current - 1));
      }
      await queryClient.invalidateQueries({ queryKey: brandQueryKey(organizationId) });
      toast.success(t(variables.isActive ? 'activateSuccess' : 'hideSuccess'));
      setStatusTarget(null);
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('statusError'));
    },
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
              flex: '0 0 auto',
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              bgcolor: (theme) => alpha(theme.palette.primary.main, 0.12),
              color: 'primary.main',
            }}
          >
            <SellOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 720 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        {canManage ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setFormBrand('new')}
            sx={{ alignSelf: { xs: 'stretch', md: 'flex-start' } }}
          >
            {t('addBrand')}
          </Button>
        ) : null}
      </Stack>

      {!canManage ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Card>
        {brandQuery.isFetching && !brandQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>
              <Chip label={t('totalCount', { count: totalCount })} color="primary" />
              <Chip label={t('pageCount', { count: brands.length })} variant="outlined" />
            </Stack>

            <Stack
              direction={{ xs: 'column', md: 'row' }}
              spacing={1.5}
              sx={{ alignItems: { md: 'center' } }}
            >
              <TextField
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}
                placeholder={t('searchPlaceholder')}
                aria-label={t('searchPlaceholder')}
                sx={{ flex: 1 }}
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
                label={t('showHidden')}
                sx={{ m: 0, whiteSpace: 'nowrap' }}
              />
            </Stack>

            {brandQuery.isLoading ? <BrandListSkeleton /> : null}

            {brandQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void brandQuery.refetch()}>
                    {t('retry')}
                  </Button>
                }
              >
                {t('loadError')}
              </Alert>
            ) : null}

            {brandQuery.isSuccess && totalCount === 0 ? (
              <EmptyState
                title={t(hasFilters ? 'noResultsTitle' : 'emptyTitle')}
                description={t(hasFilters ? 'noResultsDescription' : 'emptyDescription')}
                action={
                  canManage && !hasFilters ? (
                    <Button
                      variant="contained"
                      startIcon={<AddRoundedIcon />}
                      onClick={() => setFormBrand('new')}
                    >
                      {t('addBrand')}
                    </Button>
                  ) : undefined
                }
              />
            ) : null}

            {brands.length > 0 ? (
              <Stack spacing={1.25}>
                {brands.map((brand) => {
                  const primaryName = isArabic ? brand.name_ar : brand.name_en;
                  const secondaryName = isArabic ? brand.name_en : brand.name_ar;
                  const description = isArabic
                    ? brand.description_ar || brand.description_en
                    : brand.description_en || brand.description_ar;

                  return (
                    <Paper
                      key={brand.id}
                      variant="outlined"
                      sx={{
                        p: { xs: 1.5, sm: 2 },
                        opacity: brand.is_active ? 1 : 0.7,
                        bgcolor: brand.is_active
                          ? 'background.paper'
                          : (theme) => alpha(theme.palette.text.disabled, 0.05),
                        transition: 'border-color 160ms ease, background-color 160ms ease',
                        '&:hover': { borderColor: 'primary.main' },
                      }}
                    >
                      <Stack
                        direction={{ xs: 'column', sm: 'row' }}
                        spacing={1.5}
                        sx={{ alignItems: { sm: 'center' } }}
                      >
                        <Box
                          aria-hidden
                          sx={{
                            width: 48,
                            height: 48,
                            flex: '0 0 auto',
                            borderRadius: 3,
                            display: 'grid',
                            placeItems: 'center',
                            bgcolor: (theme) => alpha(theme.palette.primary.main, 0.12),
                            color: 'primary.dark',
                            fontWeight: 800,
                            fontSize: '1rem',
                          }}
                        >
                          {getBrandInitials(primaryName)}
                        </Box>

                        <Box sx={{ minWidth: 0, flex: 1 }}>
                          <Stack
                            direction={{ xs: 'column', sm: 'row' }}
                            spacing={{ xs: 0.25, sm: 1 }}
                            sx={{ alignItems: { sm: 'center' } }}
                          >
                            <Typography variant="subtitle1" noWrap>
                              {primaryName}
                            </Typography>
                            <Typography variant="caption" color="text.secondary" noWrap>
                              {secondaryName}
                            </Typography>
                          </Stack>
                          {description ? (
                            <Typography variant="body2" color="text.secondary" noWrap>
                              {description}
                            </Typography>
                          ) : null}
                          <Stack
                            direction="row"
                            spacing={0.75}
                            sx={{ mt: 0.75, flexWrap: 'wrap', gap: 0.5 }}
                          >
                            <Chip label={brand.slug} size="small" variant="outlined" />
                            <Chip
                              label={t('sortOrderValue', { value: brand.sort_order })}
                              size="small"
                              variant="outlined"
                            />
                            {!brand.is_active ? <Chip label={t('hidden')} size="small" /> : null}
                          </Stack>
                        </Box>

                        {canManage ? (
                          <Stack direction="row" spacing={0.25} sx={{ alignSelf: 'center' }}>
                            <Tooltip title={t('edit')}>
                              <IconButton
                                size="small"
                                aria-label={t('edit')}
                                onClick={() => setFormBrand(brand)}
                              >
                                <EditOutlinedIcon fontSize="small" />
                              </IconButton>
                            </Tooltip>
                            <Tooltip title={t(brand.is_active ? 'hide' : 'activate')}>
                              <IconButton
                                size="small"
                                color={brand.is_active ? 'default' : 'primary'}
                                aria-label={t(brand.is_active ? 'hide' : 'activate')}
                                onClick={() => setStatusTarget(brand)}
                              >
                                {brand.is_active ? (
                                  <VisibilityOffOutlinedIcon fontSize="small" />
                                ) : (
                                  <VisibilityOutlinedIcon fontSize="small" />
                                )}
                              </IconButton>
                            </Tooltip>
                          </Stack>
                        ) : null}
                      </Stack>
                    </Paper>
                  );
                })}
              </Stack>
            ) : null}

            {totalCount > BRAND_PAGE_SIZE ? (
              <Pagination
                page={page}
                count={pageCount}
                color="primary"
                shape="rounded"
                onChange={(_event, nextPage) => setPage(nextPage)}
                sx={{ alignSelf: 'center', pt: 1 }}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {formBrand ? (
        <BrandFormDialog
          organizationId={organizationId}
          {...(formBrand === 'new' ? {} : { brand: formBrand })}
          onClose={() => setFormBrand(null)}
        />
      ) : null}

      <Dialog
        open={Boolean(statusTarget)}
        onClose={statusMutation.isPending ? undefined : () => setStatusTarget(null)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>
          {t(statusTarget?.is_active ? 'hideConfirmTitle' : 'activateConfirmTitle')}
        </DialogTitle>
        <DialogContent>
          <DialogContentText>
            {t(statusTarget?.is_active ? 'hideConfirmMessage' : 'activateConfirmMessage', {
              name: isArabic ? statusTarget?.name_ar : statusTarget?.name_en,
            })}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button
            color="inherit"
            disabled={statusMutation.isPending}
            onClick={() => setStatusTarget(null)}
          >
            {t('cancel')}
          </Button>
          <Button
            variant="contained"
            color={statusTarget?.is_active ? 'warning' : 'primary'}
            disabled={!statusTarget || statusMutation.isPending}
            onClick={() => {
              if (statusTarget) {
                statusMutation.mutate({
                  brand: statusTarget,
                  isActive: !statusTarget.is_active,
                });
              }
            }}
          >
            {t(statusTarget?.is_active ? 'confirmHide' : 'confirmActivate')}
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}

function BrandListSkeleton() {
  return (
    <Stack spacing={1.25} aria-hidden>
      {[1, 2, 3, 4].map((item) => (
        <Skeleton key={item} height={92} borderRadius={14} />
      ))}
    </Stack>
  );
}

function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Stack spacing={1.25} sx={{ alignItems: 'center', textAlign: 'center', py: { xs: 5, md: 7 } }}>
      <Box
        sx={{
          width: 60,
          height: 60,
          borderRadius: 3,
          display: 'grid',
          placeItems: 'center',
          bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
          color: 'primary.main',
        }}
      >
        <SellOutlinedIcon />
      </Box>
      <Typography variant="h5">{title}</Typography>
      <Typography color="text.secondary" sx={{ maxWidth: 480 }}>
        {description}
      </Typography>
      {action ? <Box sx={{ pt: 1 }}>{action}</Box> : null}
    </Stack>
  );
}
