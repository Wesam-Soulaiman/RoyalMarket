import AddRoundedIcon from '@mui/icons-material/AddRounded';
import ConfirmationNumberOutlinedIcon from '@mui/icons-material/ConfirmationNumberOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import LocalOfferOutlinedIcon from '@mui/icons-material/LocalOfferOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  FormControlLabel,
  Grid,
  IconButton,
  InputAdornment,
  InputLabel,
  LinearProgress,
  MenuItem,
  Pagination,
  Select,
  Stack,
  Switch,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  catalogApi,
  marketingApi,
  normalizeApiError,
  type Coupon,
  type CouponWritePayload,
  type DiscountScope,
  type DiscountType,
  type Product,
  type Promotion,
  type PromotionWritePayload,
  type PaginatedResponse,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { TFunction } from 'i18next';
import { useDeferredValue, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { flattenCategoryTree } from '@/features/catalog/categories/categoryTree';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;
type MarketingTab = 'promotions' | 'coupons';
type RuleTarget = Promotion | Coupon | 'new';

export default function PromotionsPage() {
  const { t, i18n } = useTranslation('promotions');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'promotions.manage');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const locale = isArabic ? 'ar-SY' : 'en-US';
  const [tab, setTab] = useState<MarketingTab>('promotions');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formTarget, setFormTarget] = useState<RuleTarget | null>(null);
  const queryRoot = ['marketing', organizationId] as const;
  const params = {
    page,
    page_size: PAGE_SIZE,
    ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
    ...(!showInactive ? { is_active: true } : {}),
  };
  const listQuery = useQuery<PaginatedResponse<Promotion | Coupon>>({
    queryKey: [...queryRoot, tab, params],
    queryFn: async () =>
      tab === 'promotions'
        ? await marketingApi.getPromotions(organizationId, params)
        : await marketingApi.getCoupons(organizationId, params),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const summaryQuery = useQuery({
    queryKey: [...queryRoot, 'summary'],
    queryFn: () => marketingApi.getSummary(organizationId),
    enabled: Boolean(organizationId),
  });
  const rows = listQuery.data?.results ?? [];
  const total = listQuery.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const statusMutation = useMutation<Promotion | Coupon, Error, Promotion | Coupon>({
    mutationFn: (rule: Promotion | Coupon) =>
      'code' in rule
        ? marketingApi.updateCoupon(organizationId, rule.id, { is_active: !rule.is_active })
        : marketingApi.updatePromotion(organizationId, rule.id, { is_active: !rule.is_active }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryRoot });
      toast.success(t('messages.statusSaved'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.saveError')),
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
            <LocalOfferOutlinedIcon />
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
            {t(tab === 'promotions' ? 'actions.addPromotion' : 'actions.addCoupon')}
          </Button>
        ) : null}
      </Stack>

      <Grid container spacing={2}>
        <SummaryCard
          label={t('summary.activePromotions')}
          value={summaryQuery.data?.active_promotions}
        />
        <SummaryCard label={t('summary.activeCoupons')} value={summaryQuery.data?.active_coupons} />
        <SummaryCard
          label={t('summary.totalUses')}
          value={
            summaryQuery.data
              ? summaryQuery.data.promotion_uses + summaryQuery.data.coupon_uses
              : undefined
          }
        />
        <SummaryCard
          label={t('summary.totalDiscount')}
          value={
            summaryQuery.data ? formatSyp(summaryQuery.data.total_discount_syp, locale) : undefined
          }
        />
      </Grid>

      <Card sx={{ position: 'relative' }}>
        {listQuery.isFetching && !listQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Tabs
              value={tab}
              onChange={(_event, value: MarketingTab) => {
                setTab(value);
                setPage(1);
                setFormTarget(null);
              }}
            >
              <Tab
                value="promotions"
                icon={<LocalOfferOutlinedIcon />}
                iconPosition="start"
                label={t('tabs.promotions')}
              />
              <Tab
                value="coupons"
                icon={<ConfirmationNumberOutlinedIcon />}
                iconPosition="start"
                label={t('tabs.coupons')}
              />
            </Tabs>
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

            {listQuery.isLoading ? <Skeleton height={300} borderRadius={16} /> : null}
            {listQuery.isError ? <Alert severity="error">{t('messages.loadError')}</Alert> : null}
            {listQuery.isSuccess && rows.length === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <LocalOfferOutlinedIcon color="primary" sx={{ fontSize: 52 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : null}
            {rows.length ? (
              <TableContainer>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('table.name')}</TableCell>
                      <TableCell>{t('table.rule')}</TableCell>
                      <TableCell>{t('table.period')}</TableCell>
                      <TableCell>{t('table.uses')}</TableCell>
                      <TableCell>{t('table.status')}</TableCell>
                      <TableCell align="right">{t('table.actions')}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {rows.map((rule) => {
                      const coupon = 'code' in rule;
                      return (
                        <TableRow key={rule.id} hover>
                          <TableCell>
                            <Stack spacing={0.25}>
                              <Typography variant="subtitle2">
                                {isArabic ? rule.name_ar : rule.name_en}
                              </Typography>
                              {coupon ? (
                                <Chip
                                  size="small"
                                  label={rule.code}
                                  sx={{ alignSelf: 'flex-start' }}
                                />
                              ) : null}
                            </Stack>
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2">
                              {ruleLabel(rule, t)} · {t(`scope.${rule.scope}`)}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2">
                              {formatDate(rule.starts_at, locale)} –{' '}
                              {formatDate(rule.ends_at, locale)}
                            </Typography>
                          </TableCell>
                          <TableCell>{coupon ? rule.redemption_count : rule.usage_count}</TableCell>
                          <TableCell>
                            <Chip
                              size="small"
                              color={
                                rule.is_current ? 'success' : rule.is_active ? 'warning' : 'default'
                              }
                              label={t(
                                rule.is_current
                                  ? 'status.current'
                                  : rule.is_active
                                    ? 'status.scheduled'
                                    : 'status.inactive',
                              )}
                            />
                          </TableCell>
                          <TableCell align="right">
                            <Tooltip title={t('actions.edit')}>
                              <span>
                                <IconButton
                                  disabled={!canManage}
                                  onClick={() => setFormTarget(rule)}
                                >
                                  <EditOutlinedIcon fontSize="small" />
                                </IconButton>
                              </span>
                            </Tooltip>
                            <Tooltip
                              title={t(rule.is_active ? 'actions.deactivate' : 'actions.activate')}
                            >
                              <span>
                                <Switch
                                  size="small"
                                  checked={rule.is_active}
                                  disabled={!canManage || statusMutation.isPending}
                                  onChange={() => statusMutation.mutate(rule)}
                                />
                              </span>
                            </Tooltip>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </TableContainer>
            ) : null}
            {total > PAGE_SIZE ? (
              <Pagination
                page={page}
                count={pageCount}
                onChange={(_event, value) => setPage(value)}
                sx={{ alignSelf: 'center' }}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {formTarget ? (
        <RuleDialog
          kind={tab === 'promotions' ? 'promotion' : 'coupon'}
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

function SummaryCard({ label, value }: { label: string; value: string | number | undefined }) {
  return (
    <Grid size={{ xs: 12, sm: 6, xl: 3 }}>
      <Card variant="outlined">
        <CardContent>
          <Typography variant="body2" color="text.secondary">
            {label}
          </Typography>
          <Typography variant="h4" sx={{ mt: 0.75 }}>
            {value ?? '—'}
          </Typography>
        </CardContent>
      </Card>
    </Grid>
  );
}

interface RuleFormState {
  code: string;
  nameAr: string;
  nameEn: string;
  descriptionAr: string;
  descriptionEn: string;
  discountType: DiscountType;
  scope: DiscountScope;
  value: string;
  buyQuantity: string;
  getQuantity: string;
  minimum: string;
  maximum: string;
  startsAt: string;
  endsAt: string;
  priority: string;
  totalLimit: string;
  customerLimit: string;
  combinable: boolean;
  active: boolean;
  targetIds: string[];
}

function RuleDialog({
  kind,
  organizationId,
  target,
  onClose,
  onSaved,
}: {
  kind: 'promotion' | 'coupon';
  organizationId: string;
  target: RuleTarget;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const { t, i18n } = useTranslation('promotions');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [form, setForm] = useState<RuleFormState>(() => initialForm(target));
  const categoriesQuery = useQuery({
    queryKey: ['catalog', organizationId, 'categories', 'rule-targets'],
    queryFn: () => catalogApi.getCategoryTree(organizationId, false),
    enabled: form.scope === 'category',
  });
  const productsQuery = useQuery({
    queryKey: ['catalog', organizationId, 'products', 'rule-targets'],
    queryFn: () => catalogApi.getProducts(organizationId, { page_size: 100, is_active: true }),
    enabled: form.scope === 'product' || form.scope === 'variant',
  });
  const targetOptions = useMemo(
    () =>
      buildTargetOptions(
        form.scope,
        categoriesQuery.data ?? [],
        productsQuery.data?.results ?? [],
        isArabic,
      ),
    [categoriesQuery.data, form.scope, isArabic, productsQuery.data?.results],
  );
  const editing = target !== 'new';
  const saveMutation = useMutation({
    mutationFn: async () => {
      if (kind === 'promotion') {
        const payload = promotionPayload(form);
        return editing
          ? marketingApi.updatePromotion(organizationId, target.id, payload)
          : marketingApi.createPromotion(organizationId, payload);
      }
      const payload = couponPayload(form);
      return editing
        ? marketingApi.updateCoupon(organizationId, target.id, payload)
        : marketingApi.createCoupon(organizationId, payload);
    },
    onSuccess: async () => {
      toast.success(t('messages.saved'));
      await onSaved();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.saveError')),
  });
  const update = <K extends keyof RuleFormState>(key: K, value: RuleFormState[K]) =>
    setForm((current) => ({ ...current, [key]: value }));
  const valid =
    form.nameAr.trim() &&
    form.nameEn.trim() &&
    form.startsAt &&
    form.endsAt &&
    (form.scope === 'order' || form.targetIds.length > 0) &&
    (form.discountType !== 'buy_x_get_y' ||
      (Number(form.buyQuantity) > 0 && Number(form.getQuantity) > 0)) &&
    (form.discountType === 'buy_x_get_y' || Number(form.value) > 0) &&
    (kind === 'promotion' || form.code.trim());

  return (
    <Dialog open fullWidth maxWidth="md" onClose={onClose}>
      <DialogTitle>{t(editing ? `form.edit.${kind}` : `form.create.${kind}`)}</DialogTitle>
      <DialogContent dividers>
        <Grid container spacing={2} sx={{ pt: 0.5 }}>
          {kind === 'coupon' ? (
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                fullWidth
                label={t('form.code')}
                value={form.code}
                onChange={(event) => update('code', event.target.value.toUpperCase())}
              />
            </Grid>
          ) : null}
          <Grid size={{ xs: 12, md: kind === 'coupon' ? 4 : 6 }}>
            <TextField
              fullWidth
              label={t('form.nameAr')}
              value={form.nameAr}
              onChange={(event) => update('nameAr', event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: kind === 'coupon' ? 4 : 6 }}>
            <TextField
              fullWidth
              label={t('form.nameEn')}
              value={form.nameEn}
              onChange={(event) => update('nameEn', event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              multiline
              minRows={2}
              label={t('form.descriptionAr')}
              value={form.descriptionAr}
              onChange={(event) => update('descriptionAr', event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              multiline
              minRows={2}
              label={t('form.descriptionEn')}
              value={form.descriptionEn}
              onChange={(event) => update('descriptionEn', event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <FormControl fullWidth>
              <InputLabel>{t('form.discountType')}</InputLabel>
              <Select
                value={form.discountType}
                label={t('form.discountType')}
                onChange={(event) => update('discountType', event.target.value)}
              >
                <MenuItem value="percentage">{t('type.percentage')}</MenuItem>
                <MenuItem value="fixed_amount">{t('type.fixed_amount')}</MenuItem>
                {kind === 'promotion' ? (
                  <MenuItem value="buy_x_get_y">{t('type.buy_x_get_y')}</MenuItem>
                ) : null}
              </Select>
            </FormControl>
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <FormControl fullWidth>
              <InputLabel>{t('form.scope')}</InputLabel>
              <Select
                value={form.scope}
                label={t('form.scope')}
                onChange={(event) => {
                  update('scope', event.target.value);
                  update('targetIds', []);
                }}
              >
                {(['order', 'category', 'product', 'variant'] as DiscountScope[]).map((scope) => (
                  <MenuItem key={scope} value={scope}>
                    {t(`scope.${scope}`)}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
          </Grid>
          {form.discountType === 'buy_x_get_y' ? (
            <>
              <Grid size={{ xs: 6, md: 2 }}>
                <TextField
                  fullWidth
                  type="number"
                  label={t('form.buyQuantity')}
                  value={form.buyQuantity}
                  onChange={(event) => update('buyQuantity', event.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 6, md: 2 }}>
                <TextField
                  fullWidth
                  type="number"
                  label={t('form.getQuantity')}
                  value={form.getQuantity}
                  onChange={(event) => update('getQuantity', event.target.value)}
                />
              </Grid>
            </>
          ) : (
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                fullWidth
                type="number"
                label={t(form.discountType === 'percentage' ? 'form.percentage' : 'form.amount')}
                value={form.value}
                onChange={(event) => update('value', event.target.value)}
              />
            </Grid>
          )}
          {form.scope !== 'order' ? (
            <Grid size={{ xs: 12 }}>
              <FormControl fullWidth>
                <InputLabel>{t('form.targets')}</InputLabel>
                <Select
                  multiple
                  value={form.targetIds}
                  label={t('form.targets')}
                  onChange={(event) => update('targetIds', event.target.value as string[])}
                  renderValue={(selected) => t('form.selectedTargets', { count: selected.length })}
                >
                  {targetOptions.map((option) => (
                    <MenuItem key={option.id} value={option.id}>
                      <Checkbox checked={form.targetIds.includes(option.id)} />
                      {option.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
          ) : null}
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              type="datetime-local"
              label={t('form.startsAt')}
              value={form.startsAt}
              onChange={(event) => update('startsAt', event.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              type="datetime-local"
              label={t('form.endsAt')}
              value={form.endsAt}
              onChange={(event) => update('endsAt', event.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              type="number"
              label={t('form.minimum')}
              value={form.minimum}
              onChange={(event) => update('minimum', event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              fullWidth
              type="number"
              label={t('form.maximum')}
              value={form.maximum}
              onChange={(event) => update('maximum', event.target.value)}
            />
          </Grid>
          {kind === 'promotion' ? (
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                fullWidth
                type="number"
                label={t('form.priority')}
                value={form.priority}
                onChange={(event) => update('priority', event.target.value)}
              />
            </Grid>
          ) : (
            <>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField
                  fullWidth
                  type="number"
                  label={t('form.totalLimit')}
                  value={form.totalLimit}
                  onChange={(event) => update('totalLimit', event.target.value)}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField
                  fullWidth
                  type="number"
                  label={t('form.customerLimit')}
                  value={form.customerLimit}
                  onChange={(event) => update('customerLimit', event.target.value)}
                />
              </Grid>
            </>
          )}
          <Grid size={{ xs: 12 }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
              <FormControlLabel
                control={
                  <Switch
                    checked={form.active}
                    onChange={(event) => update('active', event.target.checked)}
                  />
                }
                label={t('form.active')}
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={form.combinable}
                    onChange={(event) => update('combinable', event.target.checked)}
                  />
                }
                label={t(kind === 'promotion' ? 'form.combineCoupon' : 'form.combinePromotion')}
              />
            </Stack>
          </Grid>
        </Grid>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('actions.cancel')}</Button>
        <Button
          variant="contained"
          disabled={!valid || saveMutation.isPending}
          onClick={() => saveMutation.mutate()}
        >
          {t('actions.save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function initialForm(target: RuleTarget): RuleFormState {
  const now = new Date();
  const end = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
  if (target === 'new') {
    return {
      code: '',
      nameAr: '',
      nameEn: '',
      descriptionAr: '',
      descriptionEn: '',
      discountType: 'percentage',
      scope: 'order',
      value: '10',
      buyQuantity: '2',
      getQuantity: '1',
      minimum: '',
      maximum: '',
      startsAt: localDateTime(now),
      endsAt: localDateTime(end),
      priority: '100',
      totalLimit: '',
      customerLimit: '1',
      combinable: false,
      active: true,
      targetIds: [],
    };
  }
  const coupon = 'code' in target;
  return {
    code: coupon ? target.code : '',
    nameAr: target.name_ar,
    nameEn: target.name_en,
    descriptionAr: target.description_ar,
    descriptionEn: target.description_en,
    discountType: target.discount_type,
    scope: target.scope,
    value: target.value,
    buyQuantity: !coupon && target.buy_quantity ? String(target.buy_quantity) : '2',
    getQuantity: !coupon && target.get_quantity ? String(target.get_quantity) : '1',
    minimum: target.minimum_order_syp ?? '',
    maximum: target.maximum_discount_syp ?? '',
    startsAt: localDateTime(new Date(target.starts_at)),
    endsAt: localDateTime(new Date(target.ends_at)),
    priority: !coupon ? String(target.priority) : '100',
    totalLimit: coupon && target.usage_limit_total ? String(target.usage_limit_total) : '',
    customerLimit: coupon ? String(target.usage_limit_per_customer) : '1',
    combinable: coupon ? target.is_combinable_with_promotions : target.is_combinable_with_coupon,
    active: target.is_active,
    targetIds: target.target_ids,
  };
}

function promotionPayload(form: RuleFormState): PromotionWritePayload {
  return {
    name_ar: form.nameAr.trim(),
    name_en: form.nameEn.trim(),
    description_ar: form.descriptionAr.trim(),
    description_en: form.descriptionEn.trim(),
    discount_type: form.discountType,
    scope: form.scope,
    value: form.discountType === 'buy_x_get_y' ? '0' : form.value,
    buy_quantity: form.discountType === 'buy_x_get_y' ? Number(form.buyQuantity) : null,
    get_quantity: form.discountType === 'buy_x_get_y' ? Number(form.getQuantity) : null,
    minimum_order_syp: form.minimum || null,
    maximum_discount_syp: form.maximum || null,
    starts_at: new Date(form.startsAt).toISOString(),
    ends_at: new Date(form.endsAt).toISOString(),
    priority: Number(form.priority || 100),
    is_combinable_with_coupon: form.combinable,
    is_active: form.active,
    target_ids: form.scope === 'order' ? [] : form.targetIds,
  };
}

function couponPayload(form: RuleFormState): CouponWritePayload {
  return {
    code: form.code.trim().toUpperCase(),
    name_ar: form.nameAr.trim(),
    name_en: form.nameEn.trim(),
    description_ar: form.descriptionAr.trim(),
    description_en: form.descriptionEn.trim(),
    discount_type: form.discountType === 'fixed_amount' ? 'fixed_amount' : 'percentage',
    scope: form.scope,
    value: form.value,
    minimum_order_syp: form.minimum || null,
    maximum_discount_syp: form.maximum || null,
    usage_limit_total: form.totalLimit ? Number(form.totalLimit) : null,
    usage_limit_per_customer: Number(form.customerLimit || 1),
    starts_at: new Date(form.startsAt).toISOString(),
    ends_at: new Date(form.endsAt).toISOString(),
    is_combinable_with_promotions: form.combinable,
    is_active: form.active,
    target_ids: form.scope === 'order' ? [] : form.targetIds,
  };
}

function buildTargetOptions(
  scope: DiscountScope,
  categories: Parameters<typeof flattenCategoryTree>[0],
  products: Product[],
  isArabic: boolean,
) {
  if (scope === 'category')
    return flattenCategoryTree(categories).map(({ category, depth }) => ({
      id: category.id,
      label: `${'— '.repeat(depth)}${isArabic ? category.name_ar : category.name_en}`,
    }));
  if (scope === 'product')
    return products.map((product) => ({
      id: product.id,
      label: isArabic ? product.name_ar : product.name_en,
    }));
  if (scope === 'variant')
    return products.flatMap((product) =>
      product.variants.map((variant) => ({
        id: variant.id,
        label: `${isArabic ? product.name_ar : product.name_en} — ${isArabic ? variant.name_ar : variant.name_en}`,
      })),
    );
  return [];
}

function ruleLabel(rule: Promotion | Coupon, t: TFunction<'promotions'>) {
  if (rule.discount_type === 'buy_x_get_y' && !('code' in rule))
    return t('rule.buyGet', { buy: rule.buy_quantity, get: rule.get_quantity });
  return rule.discount_type === 'percentage'
    ? t('rule.percentage', { value: rule.value })
    : t('rule.fixed', { value: rule.value });
}

function localDateTime(value: Date) {
  const offset = value.getTimezoneOffset() * 60_000;
  return new Date(value.getTime() - offset).toISOString().slice(0, 16);
}

function formatDate(value: string, locale: string) {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium' }).format(new Date(value));
}

function formatSyp(value: string, locale: string) {
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(Number(value))} ل.س`;
}
