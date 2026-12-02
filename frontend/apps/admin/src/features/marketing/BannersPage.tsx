import AddPhotoAlternateOutlinedIcon from '@mui/icons-material/AddPhotoAlternateOutlined';
import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CampaignOutlinedIcon from '@mui/icons-material/CampaignOutlined';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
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
  DialogTitle,
  FormControlLabel,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Pagination,
  Paper,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  catalogApi,
  marketingApi,
  normalizeApiError,
  type MarketingBanner,
  type MarketingBannerTargetType,
  type MarketingBannerWritePayload,
  type Product,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useEffect, useMemo, useState, type FormEvent } from 'react';
import { useDropzone } from 'react-dropzone';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import { flattenCategoryTree } from '@/features/catalog/categories/categoryTree';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 12;

export default function BannersPage() {
  const { t, i18n } = useTranslation('banners');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'promotions.manage');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formTarget, setFormTarget] = useState<MarketingBanner | 'new' | null>(null);
  const queryRoot = ['marketing-banners', organizationId] as const;
  const params = {
    page,
    page_size: PAGE_SIZE,
    ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
    ...(!showInactive ? { is_active: true } : {}),
  };
  const bannersQuery = useQuery({
    queryKey: [...queryRoot, params],
    queryFn: () => marketingApi.getBanners(organizationId, params),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.results.some((banner) => ['pending', 'processing'].includes(banner.status))
        ? 2500
        : false,
  });
  const statusMutation = useMutation({
    mutationFn: (banner: MarketingBanner) =>
      marketingApi.setBannerActive(organizationId, banner.id, !banner.is_active),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryRoot });
      toast.success(t('messages.statusSaved'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.saveError')),
  });
  const deleteMutation = useMutation({
    mutationFn: (bannerId: string) => marketingApi.deleteBanner(organizationId, bannerId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryRoot });
      toast.success(t('messages.deleted'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.deleteError')),
  });
  const banners = bannersQuery.data?.results ?? [];
  const pageCount = Math.max(1, Math.ceil((bannersQuery.data?.count ?? 0) / PAGE_SIZE));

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
            <CampaignOutlinedIcon />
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
            {t('actions.add')}
          </Button>
        ) : null}
      </Stack>

      <Card sx={{ position: 'relative' }}>
        {bannersQuery.isFetching && !bannersQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
            <TextField
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
              placeholder={t('searchPlaceholder')}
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
            />
          </Stack>
        </CardContent>
      </Card>

      {bannersQuery.isError ? (
        <Alert
          severity="error"
          action={<Button onClick={() => void bannersQuery.refetch()}>{t('actions.retry')}</Button>}
        >
          {t('messages.loadError')}
        </Alert>
      ) : bannersQuery.isLoading ? (
        <Grid container spacing={2}>
          {Array.from({ length: 4 }, (_, index) => (
            <Grid key={index} size={{ xs: 12, lg: 6 }}>
              <Skeleton height={310} borderRadius={20} />
            </Grid>
          ))}
        </Grid>
      ) : banners.length === 0 ? (
        <Paper variant="outlined" sx={{ py: 8, px: 3, textAlign: 'center' }}>
          <CampaignOutlinedIcon color="disabled" sx={{ fontSize: 54 }} />
          <Typography variant="h6" sx={{ mt: 1 }}>
            {t('empty.title')}
          </Typography>
          <Typography color="text.secondary">{t('empty.description')}</Typography>
        </Paper>
      ) : (
        <Grid container spacing={2}>
          {banners.map((banner) => (
            <Grid key={banner.id} size={{ xs: 12, lg: 6 }}>
              <BannerCard
                banner={banner}
                isArabic={isArabic}
                canManage={canManage}
                busy={statusMutation.isPending || deleteMutation.isPending}
                onEdit={() => setFormTarget(banner)}
                onToggle={() => statusMutation.mutate(banner)}
                onDelete={() => {
                  if (window.confirm(t('deleteConfirm'))) deleteMutation.mutate(banner.id);
                }}
              />
            </Grid>
          ))}
        </Grid>
      )}

      {pageCount > 1 ? (
        <Pagination page={page} count={pageCount} onChange={(_event, value) => setPage(value)} />
      ) : null}

      {formTarget ? (
        <BannerDialog
          key={formTarget === 'new' ? 'new' : formTarget.id}
          organizationId={organizationId}
          target={formTarget}
          onClose={() => setFormTarget(null)}
          onSaved={async () => {
            setFormTarget(null);
            await queryClient.invalidateQueries({ queryKey: queryRoot });
          }}
        />
      ) : null}
    </Stack>
  );
}

function BannerCard({
  banner,
  isArabic,
  canManage,
  busy,
  onEdit,
  onToggle,
  onDelete,
}: {
  banner: MarketingBanner;
  isArabic: boolean;
  canManage: boolean;
  busy: boolean;
  onEdit: () => void;
  onToggle: () => void;
  onDelete: () => void;
}) {
  const { t } = useTranslation('banners');
  const title = isArabic ? banner.title_ar : banner.title_en;
  const image = banner.desktop_url ?? banner.mobile_url;
  return (
    <Card variant="outlined" sx={{ height: '100%', overflow: 'hidden' }}>
      <Box sx={{ position: 'relative', aspectRatio: '16 / 6', bgcolor: banner.background_color }}>
        {image ? (
          <Box
            component="img"
            src={image}
            alt={title}
            loading="lazy"
            sx={{ width: '100%', height: '100%', objectFit: 'cover' }}
          />
        ) : (
          <Skeleton height="100%" borderRadius={0} />
        )}
        <Stack
          direction="row"
          spacing={0.75}
          sx={{ position: 'absolute', top: 10, insetInlineStart: 10 }}
        >
          <Chip
            size="small"
            label={t(`status.${banner.status}`)}
            color={
              banner.status === 'failed'
                ? 'error'
                : banner.status === 'ready'
                  ? 'success'
                  : 'default'
            }
          />
          <Chip size="small" label={t(`schedule.${banner.schedule_state}`)} />
        </Stack>
      </Box>
      <CardContent>
        <Stack
          direction="row"
          spacing={1.5}
          sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}
        >
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="h6" noWrap>
              {title}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {t(`targets.${banner.target_type}`)}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {t('sortOrderValue', { value: banner.sort_order })}
            </Typography>
          </Box>
          {canManage ? (
            <Stack direction="row" spacing={0.25}>
              <Switch
                size="small"
                checked={banner.is_active}
                disabled={busy}
                onChange={onToggle}
                slotProps={{ input: { 'aria-label': t('actions.toggle') } }}
              />
              <Tooltip title={t('actions.edit')}>
                <span>
                  <IconButton size="small" disabled={busy} onClick={onEdit}>
                    <EditOutlinedIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>
              <Tooltip title={t('actions.delete')}>
                <span>
                  <IconButton size="small" color="error" disabled={busy} onClick={onDelete}>
                    <DeleteOutlineRoundedIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>
            </Stack>
          ) : null}
        </Stack>
        {banner.status === 'failed' ? (
          <Alert severity="error" sx={{ mt: 1.5 }}>
            {t('messages.processingError')}
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  );
}

interface BannerFormState {
  titleAr: string;
  titleEn: string;
  descriptionAr: string;
  descriptionEn: string;
  buttonLabelAr: string;
  buttonLabelEn: string;
  altTextAr: string;
  altTextEn: string;
  targetType: MarketingBannerTargetType;
  categoryId: string;
  productId: string;
  externalUrl: string;
  backgroundColor: string;
  textColor: string;
  startsAt: string;
  endsAt: string;
  sortOrder: string;
  isActive: boolean;
}

function BannerDialog({
  organizationId,
  target,
  onClose,
  onSaved,
}: {
  organizationId: string;
  target: MarketingBanner | 'new';
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const { t, i18n } = useTranslation('banners');
  const isNew = target === 'new';
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [form, setForm] = useState<BannerFormState>(() => initialForm(target));
  const [image, setImage] = useState<File | null>(null);
  const previewUrl = useMemo(() => (image ? URL.createObjectURL(image) : null), [image]);
  useEffect(
    () => () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    },
    [previewUrl],
  );
  const categoriesQuery = useQuery({
    queryKey: ['banner-options', organizationId, 'categories'],
    queryFn: () => catalogApi.getCategoryTree(organizationId, false),
    enabled: Boolean(organizationId),
  });
  const productsQuery = useQuery({
    queryKey: ['banner-options', organizationId, 'products'],
    queryFn: () => catalogApi.getProducts(organizationId, { page: 1, page_size: 100 }),
    enabled: Boolean(organizationId),
  });
  const categories = useMemo(
    () => flattenCategoryTree(categoriesQuery.data ?? []),
    [categoriesQuery.data],
  );
  const products = productsQuery.data?.results ?? [];
  const dropzone = useDropzone({
    accept: { 'image/jpeg': ['.jpg', '.jpeg'], 'image/png': ['.png'], 'image/webp': ['.webp'] },
    multiple: false,
    maxFiles: 1,
    maxSize: 12 * 1024 * 1024,
    onDropAccepted: (files) => setImage(files[0] ?? null),
  });
  const saveMutation = useMutation({
    mutationFn: async () => {
      if (isNew && !image) throw new Error(t('validation.imageRequired'));
      const payload: MarketingBannerWritePayload = {
        title_ar: form.titleAr.trim(),
        title_en: form.titleEn.trim(),
        description_ar: form.descriptionAr.trim(),
        description_en: form.descriptionEn.trim(),
        button_label_ar: form.buttonLabelAr.trim(),
        button_label_en: form.buttonLabelEn.trim(),
        alt_text_ar: form.altTextAr.trim(),
        alt_text_en: form.altTextEn.trim(),
        target_type: form.targetType,
        target_category_id: form.targetType === 'category' ? form.categoryId : null,
        target_product_id: form.targetType === 'product' ? form.productId : null,
        external_url: form.targetType === 'external' ? form.externalUrl.trim() : '',
        background_color: form.backgroundColor,
        text_color: form.textColor,
        starts_at: new Date(form.startsAt).toISOString(),
        ends_at: new Date(form.endsAt).toISOString(),
        sort_order: Number(form.sortOrder || 0),
        is_active: form.isActive,
      };
      return isNew
        ? marketingApi.createBanner(organizationId, payload, image as File)
        : marketingApi.updateBanner(organizationId, target.id, payload, image);
    },
    onSuccess: async () => {
      toast.success(t('messages.saved'));
      await onSaved();
    },
    onError: (error) =>
      toast.error(
        normalizeApiError(error).message ||
          (error instanceof Error ? error.message : t('messages.saveError')),
      ),
  });
  const update = <K extends keyof BannerFormState>(key: K, value: BannerFormState[K]) =>
    setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    saveMutation.mutate();
  };
  const currentImage = target === 'new' ? null : (target.desktop_url ?? target.mobile_url);

  return (
    <Dialog open fullWidth maxWidth="lg" onClose={saveMutation.isPending ? undefined : onClose}>
      <Box component="form" onSubmit={submit}>
        <DialogTitle>{t(isNew ? 'form.createTitle' : 'form.editTitle')}</DialogTitle>
        <DialogContent dividers>
          <Grid container spacing={2.25}>
            <Grid size={{ xs: 12, md: 5 }}>
              <Paper
                {...dropzone.getRootProps()}
                variant="outlined"
                sx={{
                  overflow: 'hidden',
                  cursor: 'pointer',
                  borderStyle: 'dashed',
                  borderColor: dropzone.isDragReject
                    ? 'error.main'
                    : dropzone.isDragActive
                      ? 'primary.main'
                      : 'divider',
                  bgcolor: (theme) =>
                    dropzone.isDragActive
                      ? alpha(theme.palette.primary.main, 0.06)
                      : 'background.default',
                }}
              >
                <input {...dropzone.getInputProps()} />
                {previewUrl || currentImage ? (
                  <Box
                    component="img"
                    src={previewUrl ?? currentImage ?? ''}
                    alt=""
                    sx={{
                      width: '100%',
                      aspectRatio: '16 / 6',
                      objectFit: 'cover',
                      display: 'block',
                    }}
                  />
                ) : (
                  <Stack
                    spacing={1}
                    sx={{
                      minHeight: 230,
                      p: 3,
                      alignItems: 'center',
                      justifyContent: 'center',
                      textAlign: 'center',
                    }}
                  >
                    <AddPhotoAlternateOutlinedIcon color="primary" sx={{ fontSize: 52 }} />
                    <Typography sx={{ fontWeight: 800 }}>{t('form.dropTitle')}</Typography>
                    <Typography variant="body2" color="text.secondary">
                      {t('form.dropDescription')}
                    </Typography>
                    <Button component="span" variant="outlined">
                      {t('form.browse')}
                    </Button>
                  </Stack>
                )}
              </Paper>
              {dropzone.fileRejections.length ? (
                <Alert severity="error" sx={{ mt: 1 }}>
                  {t('validation.invalidImage')}
                </Alert>
              ) : null}
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
                {t('form.imageHint')}
              </Typography>
            </Grid>
            <Grid size={{ xs: 12, md: 7 }}>
              <Grid container spacing={1.75}>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    required
                    fullWidth
                    label={t('form.titleAr')}
                    value={form.titleAr}
                    onChange={(e) => update('titleAr', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    required
                    fullWidth
                    label={t('form.titleEn')}
                    value={form.titleEn}
                    onChange={(e) => update('titleEn', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    multiline
                    minRows={2}
                    label={t('form.descriptionAr')}
                    value={form.descriptionAr}
                    onChange={(e) => update('descriptionAr', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    multiline
                    minRows={2}
                    label={t('form.descriptionEn')}
                    value={form.descriptionEn}
                    onChange={(e) => update('descriptionEn', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label={t('form.buttonAr')}
                    value={form.buttonLabelAr}
                    onChange={(e) => update('buttonLabelAr', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label={t('form.buttonEn')}
                    value={form.buttonLabelEn}
                    onChange={(e) => update('buttonLabelEn', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label={t('form.altAr')}
                    value={form.altTextAr}
                    onChange={(e) => update('altTextAr', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label={t('form.altEn')}
                    value={form.altTextEn}
                    onChange={(e) => update('altTextEn', e.target.value)}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    select
                    fullWidth
                    label={t('form.targetType')}
                    value={form.targetType}
                    onChange={(e) =>
                      update('targetType', e.target.value as MarketingBannerTargetType)
                    }
                  >
                    {(
                      [
                        'none',
                        'products',
                        'offers',
                        'category',
                        'product',
                        'external',
                      ] as MarketingBannerTargetType[]
                    ).map((value) => (
                      <MenuItem key={value} value={value}>
                        {t(`targets.${value}`)}
                      </MenuItem>
                    ))}
                  </TextField>
                </Grid>
                {form.targetType === 'category' ? (
                  <Grid size={{ xs: 12, sm: 6 }}>
                    <TextField
                      required
                      select
                      fullWidth
                      label={t('form.category')}
                      value={form.categoryId}
                      onChange={(e) => update('categoryId', e.target.value)}
                    >
                      {categories.map((item) => (
                        <MenuItem key={item.category.id} value={item.category.id}>
                          {'— '.repeat(item.depth)}
                          {isArabic ? item.category.name_ar : item.category.name_en}
                        </MenuItem>
                      ))}
                    </TextField>
                  </Grid>
                ) : null}
                {form.targetType === 'product' ? (
                  <Grid size={{ xs: 12, sm: 6 }}>
                    <TextField
                      required
                      select
                      fullWidth
                      label={t('form.product')}
                      value={form.productId}
                      onChange={(e) => update('productId', e.target.value)}
                    >
                      {products.map((product: Product) => (
                        <MenuItem key={product.id} value={product.id}>
                          {isArabic ? product.name_ar : product.name_en}
                        </MenuItem>
                      ))}
                    </TextField>
                  </Grid>
                ) : null}
                {form.targetType === 'external' ? (
                  <Grid size={{ xs: 12, sm: 6 }}>
                    <TextField
                      required
                      fullWidth
                      type="url"
                      label={t('form.externalUrl')}
                      value={form.externalUrl}
                      onChange={(e) => update('externalUrl', e.target.value)}
                    />
                  </Grid>
                ) : null}
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    required
                    fullWidth
                    type="datetime-local"
                    label={t('form.startsAt')}
                    value={form.startsAt}
                    onChange={(e) => update('startsAt', e.target.value)}
                    slotProps={{ inputLabel: { shrink: true } }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    required
                    fullWidth
                    type="datetime-local"
                    label={t('form.endsAt')}
                    value={form.endsAt}
                    onChange={(e) => update('endsAt', e.target.value)}
                    slotProps={{ inputLabel: { shrink: true } }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 4 }}>
                  <TextField
                    fullWidth
                    type="number"
                    label={t('form.sortOrder')}
                    value={form.sortOrder}
                    onChange={(e) => update('sortOrder', e.target.value)}
                    slotProps={{ htmlInput: { min: 0 } }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 4 }}>
                  <TextField
                    fullWidth
                    type="color"
                    label={t('form.backgroundColor')}
                    value={form.backgroundColor}
                    onChange={(e) => update('backgroundColor', e.target.value.toUpperCase())}
                    slotProps={{
                      inputLabel: { shrink: true },
                      input: {
                        startAdornment: (
                          <InputAdornment position="start">{form.backgroundColor}</InputAdornment>
                        ),
                      },
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 4 }}>
                  <TextField
                    fullWidth
                    type="color"
                    label={t('form.textColor')}
                    value={form.textColor}
                    onChange={(e) => update('textColor', e.target.value.toUpperCase())}
                    slotProps={{
                      inputLabel: { shrink: true },
                      input: {
                        startAdornment: (
                          <InputAdornment position="start">{form.textColor}</InputAdornment>
                        ),
                      },
                    }}
                  />
                </Grid>
                <Grid size={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={form.isActive}
                        onChange={(e) => update('isActive', e.target.checked)}
                      />
                    }
                    label={t('form.active')}
                  />
                </Grid>
              </Grid>
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={saveMutation.isPending}>
            {t('actions.cancel')}
          </Button>
          <Button type="submit" variant="contained" disabled={saveMutation.isPending}>
            {saveMutation.isPending ? t('actions.saving') : t('actions.save')}
          </Button>
        </DialogActions>
      </Box>
    </Dialog>
  );
}

function initialForm(target: MarketingBanner | 'new'): BannerFormState {
  if (target !== 'new') {
    return {
      titleAr: target.title_ar,
      titleEn: target.title_en,
      descriptionAr: target.description_ar,
      descriptionEn: target.description_en,
      buttonLabelAr: target.button_label_ar,
      buttonLabelEn: target.button_label_en,
      altTextAr: target.alt_text_ar,
      altTextEn: target.alt_text_en,
      targetType: target.target_type,
      categoryId: target.target_category_id ?? '',
      productId: target.target_product_id ?? '',
      externalUrl: target.external_url,
      backgroundColor: target.background_color,
      textColor: target.text_color,
      startsAt: toLocalDateTime(target.starts_at),
      endsAt: toLocalDateTime(target.ends_at),
      sortOrder: String(target.sort_order),
      isActive: target.is_active,
    };
  }
  const startsAt = new Date();
  const endsAt = new Date(startsAt.getTime() + 30 * 24 * 60 * 60 * 1000);
  return {
    titleAr: '',
    titleEn: '',
    descriptionAr: '',
    descriptionEn: '',
    buttonLabelAr: '',
    buttonLabelEn: '',
    altTextAr: '',
    altTextEn: '',
    targetType: 'none',
    categoryId: '',
    productId: '',
    externalUrl: '',
    backgroundColor: '#E7F7F4',
    textColor: '#1E3535',
    startsAt: toLocalDateTime(startsAt.toISOString()),
    endsAt: toLocalDateTime(endsAt.toISOString()),
    sortOrder: '100',
    isActive: true,
  };
}

function toLocalDateTime(value: string): string {
  const date = new Date(value);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}
