import AddRoundedIcon from '@mui/icons-material/AddRounded';
import DocumentScannerOutlinedIcon from '@mui/icons-material/DocumentScannerOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import {
  Alert,
  Avatar,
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
import { catalogApi, normalizeApiError, type Product } from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { brandQueryKey } from '@/features/catalog/brands/brandList';
import {
  categoryTreeQueryKey,
  flattenCategoryTree,
} from '@/features/catalog/categories/categoryTree';
import ProductFormDialog from '@/features/catalog/products/ProductFormDialog';
import ProductSpreadsheetDialog from '@/features/catalog/products/ProductSpreadsheetDialog';
import {
  formatProductPrice,
  getDefaultVariant,
  getProductPageCount,
  PRODUCT_PAGE_SIZE,
  productListQueryKey,
  productQueryKey,
} from '@/features/catalog/products/productList';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

export default function ProductsPage() {
  const { t, i18n } = useTranslation('products');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'catalog.manage');
  const canImport = hasPermission(membership, 'products.import');
  const canBulkUpdate = hasPermission(membership, 'products.bulk_update');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar' : 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [categoryId, setCategoryId] = useState('');
  const [brandId, setBrandId] = useState('');
  const [formProduct, setFormProduct] = useState<Product | null | 'new'>(null);
  const [statusTarget, setStatusTarget] = useState<Product | null>(null);
  const [spreadsheetOpen, setSpreadsheetOpen] = useState(false);

  const productQuery = useQuery({
    queryKey: productListQueryKey(
      organizationId,
      page,
      deferredSearch,
      showInactive,
      categoryId,
      brandId,
    ),
    queryFn: () =>
      catalogApi.getProducts(organizationId, {
        page,
        page_size: PRODUCT_PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(!showInactive ? { is_active: true } : {}),
        ...(categoryId ? { category_id: categoryId } : {}),
        ...(brandId ? { brand_id: brandId } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const categoryQuery = useQuery({
    queryKey: [...categoryTreeQueryKey(organizationId), { productsFilter: true }],
    queryFn: () => catalogApi.getCategoryTree(organizationId, true),
    enabled: Boolean(organizationId),
  });
  const brandQuery = useQuery({
    queryKey: [...brandQueryKey(organizationId), { productsFilter: true }],
    queryFn: () => catalogApi.getBrands(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId),
  });

  const products = productQuery.data?.results ?? [];
  const totalCount = productQuery.data?.count ?? 0;
  const pageCount = getProductPageCount(totalCount);
  const categories = flattenCategoryTree(categoryQuery.data ?? []);
  const brands = brandQuery.data?.results ?? [];
  const hasFilters = Boolean(deferredSearch.trim() || showInactive || categoryId || brandId);

  const statusMutation = useMutation({
    mutationFn: ({ product, isActive }: { product: Product; isActive: boolean }) =>
      catalogApi.setProductActive(organizationId, product.id, isActive),
    onSuccess: async (_product, variables) => {
      if (!variables.isActive && !showInactive && products.length === 1 && page > 1) {
        setPage((current) => Math.max(1, current - 1));
      }
      await queryClient.invalidateQueries({ queryKey: productQueryKey(organizationId) });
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
            <Inventory2OutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 760 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1}
          sx={{ alignSelf: { xs: 'stretch', md: 'flex-start' } }}
        >
          {canImport || canBulkUpdate ? (
            <Button
              variant="outlined"
              startIcon={<DocumentScannerOutlinedIcon />}
              onClick={() => setSpreadsheetOpen(true)}
            >
              {t('excel.open')}
            </Button>
          ) : null}
          {canManage ? (
            <Button
              variant="contained"
              startIcon={<AddRoundedIcon />}
              onClick={() => setFormProduct('new')}
            >
              {t('addProduct')}
            </Button>
          ) : null}
        </Stack>
      </Stack>

      {!canManage ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Card sx={{ position: 'relative' }}>
        {productQuery.isFetching && !productQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>
              <Chip label={t('totalCount', { count: totalCount })} color="primary" />
              <Chip label={t('pageCount', { count: products.length })} variant="outlined" />
            </Stack>
            <Grid container spacing={1.5}>
              <Grid size={{ xs: 12, lg: 5 }}>
                <TextField
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setPage(1);
                  }}
                  placeholder={t('searchPlaceholder')}
                  aria-label={t('searchPlaceholder')}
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
              </Grid>
              <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                <SearchSelect
                  label={t('categoryFilter')}
                  value={categoryId}
                  options={[
                    { value: '', label: t('allCategories') },
                    ...categories.map(({ category, depth }) => ({
                      value: category.id,
                      label: `${'— '.repeat(depth)}${isArabic ? category.name_ar : category.name_en}`,
                      keywords: [category.name_ar, category.name_en],
                    })),
                  ]}
                  onChange={(value) => {
                    setCategoryId(value ?? '');
                    setPage(1);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, sm: 6, lg: 2 }}>
                <SearchSelect
                  label={t('brandFilter')}
                  value={brandId}
                  options={[
                    { value: '', label: t('allBrands') },
                    { value: 'none', label: t('withoutBrand') },
                    ...brands.map((brand) => ({
                      value: brand.id,
                      label: isArabic ? brand.name_ar : brand.name_en,
                      keywords: [brand.name_ar, brand.name_en],
                    })),
                  ]}
                  onChange={(value) => {
                    setBrandId(value ?? '');
                    setPage(1);
                  }}
                />
              </Grid>
              <Grid size={{ xs: 12, lg: 2 }} sx={{ display: 'flex', alignItems: 'center' }}>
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
              </Grid>
            </Grid>

            {productQuery.isLoading ? <ProductListSkeleton /> : null}
            {productQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void productQuery.refetch()}>
                    {t('retry')}
                  </Button>
                }
              >
                {t('loadError')}
              </Alert>
            ) : null}
            {productQuery.isSuccess && totalCount === 0 ? (
              <Stack spacing={1.25} sx={{ alignItems: 'center', textAlign: 'center', py: 7 }}>
                <Box
                  sx={{
                    width: 64,
                    height: 64,
                    borderRadius: 3,
                    display: 'grid',
                    placeItems: 'center',
                    bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                    color: 'primary.main',
                  }}
                >
                  <Inventory2OutlinedIcon />
                </Box>
                <Typography variant="h5">
                  {t(hasFilters ? 'noResultsTitle' : 'emptyTitle')}
                </Typography>
                <Typography color="text.secondary">
                  {t(hasFilters ? 'noResultsDescription' : 'emptyDescription')}
                </Typography>
                {canManage && !hasFilters ? (
                  <Button variant="contained" onClick={() => setFormProduct('new')}>
                    {t('addProduct')}
                  </Button>
                ) : null}
              </Stack>
            ) : null}

            {products.length > 0 ? (
              <Grid container spacing={2}>
                {products.map((product) => {
                  const defaultVariant = getDefaultVariant(product);
                  const primaryName = isArabic ? product.name_ar : product.name_en;
                  const secondaryName = isArabic ? product.name_en : product.name_ar;
                  const categoryName = isArabic
                    ? product.category.name_ar
                    : product.category.name_en;
                  const brandName = product.brand
                    ? isArabic
                      ? product.brand.name_ar
                      : product.brand.name_en
                    : null;
                  const primaryImage =
                    product.images.find(
                      (image) =>
                        image.is_primary && image.status === 'ready' && image.thumbnail_url,
                    ) ??
                    product.images.find((image) => image.status === 'ready' && image.thumbnail_url);
                  return (
                    <Grid key={product.id} size={{ xs: 12, md: 6, xl: 4 }}>
                      <Card
                        variant="outlined"
                        sx={{
                          height: '100%',
                          opacity: product.is_active ? 1 : 0.68,
                          bgcolor: product.is_active
                            ? 'background.paper'
                            : (theme) => alpha(theme.palette.text.disabled, 0.04),
                          transition: 'border-color 160ms ease, transform 160ms ease',
                          '&:hover': { borderColor: 'primary.main', transform: 'translateY(-2px)' },
                        }}
                      >
                        <CardContent sx={{ height: '100%' }}>
                          <Stack spacing={1.5} sx={{ height: '100%' }}>
                            <Stack direction="row" spacing={1.25}>
                              <Box
                                aria-hidden
                                sx={{
                                  width: 64,
                                  height: 64,
                                  flex: '0 0 auto',
                                  borderRadius: 3,
                                  display: 'grid',
                                  placeItems: 'center',
                                  bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                                  color: 'primary.main',
                                }}
                              >
                                {primaryImage?.thumbnail_url ? (
                                  <Box
                                    component="img"
                                    src={primaryImage.thumbnail_url}
                                    alt={
                                      (isArabic
                                        ? primaryImage.alt_text_ar
                                        : primaryImage.alt_text_en) || primaryName
                                    }
                                    loading="lazy"
                                    width={primaryImage.thumbnail_width}
                                    height={primaryImage.thumbnail_height}
                                    sx={{ width: '100%', height: '100%', objectFit: 'contain' }}
                                  />
                                ) : (
                                  <Inventory2OutlinedIcon />
                                )}
                              </Box>
                              <Box sx={{ minWidth: 0, flex: 1 }}>
                                <Typography variant="subtitle1" noWrap>
                                  {primaryName}
                                </Typography>
                                <Typography variant="caption" color="text.secondary" noWrap>
                                  {secondaryName}
                                </Typography>
                                <Typography variant="body2" color="text.secondary" noWrap>
                                  {categoryName}
                                  {brandName ? ` · ${brandName}` : ''}
                                </Typography>
                              </Box>
                              {canManage ? (
                                <Stack direction="row" spacing={0.25}>
                                  <Tooltip title={t('edit')}>
                                    <IconButton
                                      size="small"
                                      aria-label={t('edit')}
                                      onClick={() => setFormProduct(product)}
                                    >
                                      <EditOutlinedIcon fontSize="small" />
                                    </IconButton>
                                  </Tooltip>
                                  <Tooltip title={t(product.is_active ? 'hide' : 'activate')}>
                                    <IconButton
                                      size="small"
                                      aria-label={t(product.is_active ? 'hide' : 'activate')}
                                      onClick={() => setStatusTarget(product)}
                                    >
                                      {product.is_active ? (
                                        <VisibilityOffOutlinedIcon fontSize="small" />
                                      ) : (
                                        <VisibilityOutlinedIcon fontSize="small" />
                                      )}
                                    </IconButton>
                                  </Tooltip>
                                </Stack>
                              ) : null}
                            </Stack>
                            <Stack
                              direction="row"
                              spacing={0.75}
                              sx={{ flexWrap: 'wrap', gap: 0.5 }}
                            >
                              <Chip
                                size="small"
                                label={t('variantCount', { count: product.variants.length })}
                                variant="outlined"
                              />
                              {defaultVariant?.sku ? (
                                <Chip size="small" label={defaultVariant.sku} variant="outlined" />
                              ) : null}
                              {!product.is_active ? (
                                <Chip size="small" label={t('hidden')} />
                              ) : null}
                              {defaultVariant?.option_selections.map((selection) => (
                                <Chip
                                  key={selection.option_id}
                                  size="small"
                                  variant="outlined"
                                  avatar={
                                    selection.color_hex ? (
                                      <Avatar
                                        sx={{
                                          bgcolor: `${selection.color_hex} !important`,
                                          width: 16,
                                          height: 16,
                                        }}
                                      />
                                    ) : undefined
                                  }
                                  label={
                                    isArabic ? selection.value_name_ar : selection.value_name_en
                                  }
                                />
                              ))}
                            </Stack>
                            <Box sx={{ flex: 1 }} />
                            {defaultVariant ? (
                              <Stack direction="row" sx={{ alignItems: 'baseline', gap: 1 }}>
                                <Typography variant="h5" color="primary.main">
                                  {formatProductPrice(
                                    defaultVariant.offer_price ?? defaultVariant.sale_price,
                                    defaultVariant.sale_currency,
                                    language,
                                  )}
                                </Typography>
                                {defaultVariant.offer_price ? (
                                  <Typography
                                    variant="body2"
                                    color="text.secondary"
                                    sx={{ textDecoration: 'line-through' }}
                                  >
                                    {formatProductPrice(
                                      defaultVariant.sale_price,
                                      defaultVariant.sale_currency,
                                      language,
                                    )}
                                  </Typography>
                                ) : null}
                              </Stack>
                            ) : null}
                          </Stack>
                        </CardContent>
                      </Card>
                    </Grid>
                  );
                })}
              </Grid>
            ) : null}
            {totalCount > PRODUCT_PAGE_SIZE ? (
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

      {formProduct ? (
        <ProductFormDialog
          organizationId={organizationId}
          {...(formProduct === 'new' ? {} : { product: formProduct })}
          onClose={() => setFormProduct(null)}
        />
      ) : null}

      {spreadsheetOpen ? (
        <ProductSpreadsheetDialog
          organizationId={organizationId}
          canBulkUpdate={canBulkUpdate}
          canImport={canImport}
          onClose={() => setSpreadsheetOpen(false)}
        />
      ) : null}

      <Dialog
        open={Boolean(statusTarget)}
        onClose={statusMutation.isPending ? undefined : () => setStatusTarget(null)}
        fullWidth
        maxWidth="sm"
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
                  product: statusTarget,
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

function ProductListSkeleton() {
  return (
    <Grid container spacing={2} aria-hidden>
      {[1, 2, 3, 4, 5, 6].map((item) => (
        <Grid key={item} size={{ xs: 12, md: 6, xl: 4 }}>
          <Skeleton height={205} borderRadius={16} />
        </Grid>
      ))}
    </Grid>
  );
}
