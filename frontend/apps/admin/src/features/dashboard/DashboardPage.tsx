import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import AssignmentReturnOutlinedIcon from '@mui/icons-material/AssignmentReturnOutlined';
import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import LocalMallOutlinedIcon from '@mui/icons-material/LocalMallOutlined';
import LocalOfferOutlinedIcon from '@mui/icons-material/LocalOfferOutlined';
import PaidOutlinedIcon from '@mui/icons-material/PaidOutlined';
import PointOfSaleOutlinedIcon from '@mui/icons-material/PointOfSaleOutlined';
import QueryStatsRoundedIcon from '@mui/icons-material/QueryStatsRounded';
import ReceiptLongOutlinedIcon from '@mui/icons-material/ReceiptLongOutlined';
import RefreshRoundedIcon from '@mui/icons-material/RefreshRounded';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import TrendingUpRoundedIcon from '@mui/icons-material/TrendingUpRounded';
import WarningAmberRoundedIcon from '@mui/icons-material/WarningAmberRounded';
import {
  Alert,
  Box,
  Button,
  Card,
  CardActionArea,
  CardContent,
  Divider,
  Grid,
  LinearProgress,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
  type SvgIconProps,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  normalizeApiError,
  reportsApi,
  type DashboardDailyMetric,
  type DashboardRankedMetric,
  type ReportPeriodPreset,
} from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';
import { useState, type ElementType, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { useNavigate } from 'react-router-dom';

import { posAppUrl } from '@/app/config';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

interface QuickLink {
  labelKey: string;
  path: string;
  icon: ElementType<SvgIconProps>;
  permission: string;
  external?: boolean;
}

const quickLinks: QuickLink[] = [
  {
    labelKey: 'cashier',
    path: posAppUrl,
    icon: PointOfSaleOutlinedIcon,
    permission: 'pos.sell',
    external: true,
  },
  { labelKey: 'orders', path: '/orders', icon: LocalMallOutlinedIcon, permission: 'orders.view' },
  {
    labelKey: 'inventory',
    path: '/inventory',
    icon: Inventory2OutlinedIcon,
    permission: 'inventory.view',
  },
  {
    labelKey: 'purchases',
    path: '/procurement/purchases',
    icon: ReceiptLongOutlinedIcon,
    permission: 'purchases.view',
  },
  {
    labelKey: 'products',
    path: '/catalog/products',
    icon: SellOutlinedIcon,
    permission: 'catalog.view',
  },
  {
    labelKey: 'roles',
    path: '/access/roles',
    icon: ShieldOutlinedIcon,
    permission: 'roles.view',
  },
  {
    labelKey: 'promotions',
    path: '/marketing/promotions',
    icon: LocalOfferOutlinedIcon,
    permission: 'promotions.manage',
  },
];

const periodOptions: ReportPeriodPreset[] = ['today', 'week', 'month', 'custom'];

export default function DashboardPage() {
  const { t, i18n } = useTranslation('dashboard');
  const { t: tc } = useTranslation('common');
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canViewReports = hasPermission(membership, 'reports.view_sales');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const locale = isArabic ? 'ar-SY' : 'en-US';
  const displayName = user?.full_name.trim() || user?.phone_number || '';
  const storeName = membership
    ? isArabic
      ? membership.organization.name_ar
      : membership.organization.name_en
    : '';
  const [period, setPeriod] = useState<ReportPeriodPreset>('month');
  const [dateFrom, setDateFrom] = useState(() => localIsoDate(firstDayOfMonth()));
  const [dateTo, setDateTo] = useState(() => localIsoDate(new Date()));

  const query = useQuery({
    queryKey: ['dashboard-report', organizationId, period, dateFrom, dateTo],
    queryFn: () =>
      reportsApi.getDashboard(organizationId, {
        period,
        ...(period === 'custom' ? { date_from: dateFrom, date_to: dateTo } : {}),
      }),
    enabled:
      Boolean(organizationId) &&
      canViewReports &&
      (period !== 'custom' || (Boolean(dateFrom) && Boolean(dateTo) && dateFrom <= dateTo)),
    staleTime: 45_000,
  });

  const visibleLinks = quickLinks.filter((link) => hasPermission(membership, link.permission));
  const data = query.data;
  const error = query.isError ? normalizeApiError(query.error) : null;

  const metrics = data
    ? [
        {
          label: t('metrics.sales'),
          value: formatSyp(data.sales.net_sales_syp, locale, t('currency.syp')),
          hint: t('metrics.refunds', {
            value: formatSyp(data.sales.refunds_syp, locale, t('currency.syp')),
          }),
          icon: PaidOutlinedIcon,
          color: '#22B3A4',
        },
        {
          label: t('metrics.orders'),
          value: formatNumber(data.sales.orders_created, locale),
          hint: t('metrics.activeOrders', { count: data.sales.active_orders }),
          icon: LocalMallOutlinedIcon,
          color: '#3E7CC4',
        },
        {
          label: t('metrics.averageOrder'),
          value: formatSyp(data.sales.average_order_value_syp, locale, t('currency.syp')),
          hint: t('metrics.completedBasis'),
          icon: TrendingUpRoundedIcon,
          color: '#8B6EC1',
        },
        {
          label: t('metrics.cashCollected'),
          value: formatSyp(data.sales.cash_collected_syp, locale, t('currency.syp')),
          hint: t('metrics.cashOutstanding', {
            value: formatSyp(data.sales.cash_outstanding_syp, locale, t('currency.syp')),
          }),
          icon: ReceiptLongOutlinedIcon,
          color: '#4A9E72',
        },
      ]
    : [];

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', lg: 'row' }}
        spacing={2}
        sx={{ alignItems: { lg: 'flex-end' }, justifyContent: 'space-between' }}
      >
        <Box>
          <Typography variant="h3" component="h2">
            {t('greeting', { name: displayName })}
          </Typography>
          <Typography color="text.secondary" sx={{ mt: 0.5 }}>
            {t('subtitle', { store: storeName })}
          </Typography>
        </Box>

        {canViewReports ? (
          <Stack spacing={1} sx={{ alignItems: { xs: 'stretch', sm: 'flex-end' } }}>
            <ToggleButtonGroup
              exclusive
              size="small"
              value={period}
              onChange={(_event, value: ReportPeriodPreset | null) => value && setPeriod(value)}
              aria-label={t('period.label')}
              sx={{ bgcolor: 'background.paper', alignSelf: { sm: 'flex-end' } }}
            >
              {periodOptions.map((option) => (
                <ToggleButton key={option} value={option} sx={{ px: { xs: 1.25, sm: 2 } }}>
                  {t(`period.${option}`)}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
            {period === 'custom' ? (
              <Stack direction="row" spacing={1}>
                <TextField
                  type="date"
                  label={t('period.from')}
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                  slotProps={{ inputLabel: { shrink: true } }}
                  error={Boolean(dateFrom && dateTo && dateFrom > dateTo)}
                />
                <TextField
                  type="date"
                  label={t('period.to')}
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                  slotProps={{ inputLabel: { shrink: true } }}
                  error={Boolean(dateFrom && dateTo && dateFrom > dateTo)}
                />
              </Stack>
            ) : null}
          </Stack>
        ) : null}
      </Stack>

      {!canViewReports ? (
        <Alert severity="info" icon={<QueryStatsRoundedIcon />}>
          {t('noReportPermission')}
        </Alert>
      ) : null}

      {error ? (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              startIcon={<RefreshRoundedIcon />}
              onClick={() => void query.refetch()}
            >
              {tc('retry')}
            </Button>
          }
        >
          {error.message || t('loadError')}
        </Alert>
      ) : null}

      {canViewReports && query.isLoading ? <DashboardSkeleton /> : null}

      {data ? (
        <>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1}
            sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
          >
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
              <CalendarMonthOutlinedIcon color="primary" fontSize="small" />
              <Typography variant="subtitle2">
                {formatDateRange(data.period.date_from, data.period.date_to, locale)}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {t('updatedAt', { value: formatDateTime(data.generated_at, locale) })}
              </Typography>
            </Stack>
            <Typography variant="caption" color="text.secondary">
              {t('cacheHint', { seconds: data.cache_ttl_seconds })}
            </Typography>
          </Stack>

          <Grid container spacing={2}>
            {metrics.map((metric) => (
              <MetricCard key={metric.label} {...metric} />
            ))}
          </Grid>

          <Grid container spacing={3}>
            <Grid size={{ xs: 12, xl: 8 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent>
                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', mb: 2.5 }}
                  >
                    <Box>
                      <Typography variant="h5">{t('chart.title')}</Typography>
                      <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25 }}>
                        {t('chart.subtitle')}
                      </Typography>
                    </Box>
                    <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
                      <ChartLegend color="#22B3A4" label={t('chart.sales')} />
                      <ChartLegend color="#8B6EC1" label={t('chart.collected')} dashed />
                    </Stack>
                  </Stack>
                  <SalesTrendChart
                    data={data.daily_series}
                    locale={locale}
                    emptyLabel={t('chart.empty')}
                    ariaLabel={t('chart.ariaLabel')}
                    currencyLabel={t('currency.syp')}
                  />
                </CardContent>
              </Card>
            </Grid>

            <Grid size={{ xs: 12, md: 6, xl: 4 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent>
                  <Stack
                    direction="row"
                    sx={{ alignItems: 'center', justifyContent: 'space-between' }}
                  >
                    <Box>
                      <Typography variant="h5">{t('orders.title')}</Typography>
                      <Typography variant="body2" color="text.secondary">
                        {t('orders.subtitle')}
                      </Typography>
                    </Box>
                    <LocalMallOutlinedIcon color="primary" />
                  </Stack>
                  <Stack spacing={1.5} sx={{ mt: 2.5 }}>
                    <StatusRow
                      label={t('orders.delivered')}
                      value={data.sales.delivered_orders}
                      color="success.main"
                      locale={locale}
                    />
                    <StatusRow
                      label={t('orders.active')}
                      value={data.sales.active_orders}
                      color="info.main"
                      locale={locale}
                    />
                    <StatusRow
                      label={t('orders.cancelled')}
                      value={data.sales.cancelled_orders}
                      color="error.main"
                      locale={locale}
                    />
                    <StatusRow
                      label={t('orders.rejected')}
                      value={data.sales.rejected_orders}
                      color="warning.main"
                      locale={locale}
                    />
                  </Stack>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          <Grid container spacing={3}>
            <Grid size={{ xs: 12, lg: 6 }}>
              <RankingCard
                title={t('ranking.products')}
                emptyLabel={t('ranking.emptyProducts')}
                rows={data.top_products}
                locale={locale}
                isArabic={isArabic}
                currencyLabel={t('currency.syp')}
                icon={<SellOutlinedIcon />}
              />
            </Grid>
            <Grid size={{ xs: 12, lg: 6 }}>
              <RankingCard
                title={t('ranking.categories')}
                emptyLabel={t('ranking.emptyCategories')}
                rows={data.top_categories}
                locale={locale}
                isArabic={isArabic}
                currencyLabel={t('currency.syp')}
                icon={<CategoryOutlinedIcon />}
              />
            </Grid>
          </Grid>

          <Grid container spacing={3}>
            <Grid size={{ xs: 12, md: 6, xl: data.sales.profit_visible ? 3 : 4 }}>
              <OverviewCard
                title={t('inventory.title')}
                subtitle={t('inventory.subtitle')}
                icon={<Inventory2OutlinedIcon />}
                rows={[
                  [t('inventory.tracked'), formatNumber(data.inventory.tracked_variants, locale)],
                  [t('inventory.low'), formatNumber(data.inventory.low_stock, locale)],
                  [t('inventory.out'), formatNumber(data.inventory.out_of_stock, locale)],
                  [
                    t('inventory.expiring'),
                    formatNumber(data.inventory.expiring_within_30_days, locale),
                  ],
                ]}
                warning={data.inventory.low_stock + data.inventory.out_of_stock > 0}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6, xl: data.sales.profit_visible ? 3 : 4 }}>
              <OverviewCard
                title={t('procurement.title')}
                subtitle={t('procurement.subtitle')}
                icon={<BusinessOutlinedIcon />}
                rows={[
                  [
                    t('procurement.purchases'),
                    formatUsd(data.procurement.purchases_usd, locale, t('currency.usd')),
                  ],
                  [
                    t('procurement.paid'),
                    formatUsd(data.procurement.paid_usd, locale, t('currency.usd')),
                  ],
                  [
                    t('procurement.periodOutstanding'),
                    formatUsd(data.procurement.period_outstanding_usd, locale, t('currency.usd')),
                  ],
                  [
                    t('procurement.totalOutstanding'),
                    formatUsd(data.procurement.supplier_outstanding_usd, locale, t('currency.usd')),
                  ],
                ]}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6, xl: data.sales.profit_visible ? 3 : 4 }}>
              <OverviewCard
                title={t('returns.title')}
                subtitle={t('returns.subtitle')}
                icon={<AssignmentReturnOutlinedIcon />}
                rows={[
                  [t('returns.count'), formatNumber(data.returns.return_count, locale)],
                  [
                    t('returns.refunded'),
                    formatSyp(data.returns.total_refunds_syp, locale, t('currency.syp')),
                  ],
                  [
                    t('returns.saleable'),
                    formatNumber(Number(data.returns.saleable_quantity), locale),
                  ],
                  [
                    t('returns.damaged'),
                    formatNumber(Number(data.returns.damaged_quantity), locale),
                  ],
                ]}
                warning={data.returns.damaged_quantity !== '0.000'}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6, xl: 3 }}>
              <OverviewCard
                title={t('marketing.title')}
                subtitle={t('marketing.subtitle')}
                icon={<LocalOfferOutlinedIcon />}
                rows={[
                  [
                    t('marketing.totalDiscount'),
                    formatSyp(data.marketing.total_discount_syp, locale, t('currency.syp')),
                  ],
                  [
                    t('marketing.promotionDiscount'),
                    formatSyp(data.marketing.promotion_discount_syp, locale, t('currency.syp')),
                  ],
                  [
                    t('marketing.couponDiscount'),
                    formatSyp(data.marketing.coupon_discount_syp, locale, t('currency.syp')),
                  ],
                  [
                    t('marketing.uses'),
                    formatNumber(
                      data.marketing.promotion_uses + data.marketing.coupon_uses,
                      locale,
                    ),
                  ],
                ]}
              />
            </Grid>
            {data.sales.profit_visible ? (
              <Grid size={{ xs: 12, md: 6, xl: 3 }}>
                <Card
                  sx={{
                    height: '100%',
                    color: 'common.white',
                    background: 'linear-gradient(145deg, #127A70 0%, #22B3A4 100%)',
                    border: 0,
                  }}
                >
                  <CardContent sx={{ height: '100%' }}>
                    <Stack sx={{ height: '100%', justifyContent: 'space-between' }} spacing={3}>
                      <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
                        <Box>
                          <Typography variant="h5">{t('profit.title')}</Typography>
                          <Typography variant="body2" sx={{ opacity: 0.8 }}>
                            {t('profit.subtitle')}
                          </Typography>
                        </Box>
                        <TrendingUpRoundedIcon />
                      </Stack>
                      <Box>
                        <Typography variant="h3">
                          {formatSyp(
                            data.sales.estimated_profit_syp ?? '0',
                            locale,
                            t('currency.syp'),
                          )}
                        </Typography>
                        <Tooltip title={t('profit.explanation')}>
                          <Typography variant="caption" sx={{ opacity: 0.82, cursor: 'help' }}>
                            {t('profit.estimatedHint')}
                          </Typography>
                        </Tooltip>
                      </Box>
                    </Stack>
                  </CardContent>
                </Card>
              </Grid>
            ) : null}
          </Grid>
        </>
      ) : null}

      <Card>
        <CardContent>
          <Typography variant="h5">{t('quickAccess')}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.25, mb: 2 }}>
            {t('quickAccessSubtitle')}
          </Typography>
          <Grid container spacing={1.5}>
            {visibleLinks.map(({ labelKey, path, icon: Icon, external }) => (
              <Grid key={path} size={{ xs: 12, sm: 6, lg: 4, xl: 2.4 }}>
                <CardActionArea
                  onClick={() => {
                    if (external) {
                      window.open(path, '_blank', 'noopener,noreferrer');
                      return;
                    }
                    void navigate(path);
                  }}
                  sx={{ borderRadius: 3, border: '1px solid', borderColor: 'divider', p: 1.5 }}
                >
                  <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
                    <Box
                      sx={{
                        width: 40,
                        height: 40,
                        borderRadius: 2.25,
                        display: 'grid',
                        placeItems: 'center',
                        bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                        color: 'primary.main',
                      }}
                    >
                      <Icon fontSize="small" />
                    </Box>
                    <Typography variant="subtitle2">{tc(labelKey)}</Typography>
                  </Stack>
                </CardActionArea>
              </Grid>
            ))}
          </Grid>
        </CardContent>
      </Card>
    </Stack>
  );
}

interface MetricCardProps {
  label: string;
  value: string;
  hint: string;
  icon: ElementType<SvgIconProps>;
  color: string;
}

function MetricCard({ label, value, hint, icon: Icon, color }: MetricCardProps) {
  return (
    <Grid size={{ xs: 12, sm: 6, xl: 3 }}>
      <Card sx={{ height: '100%' }}>
        <CardContent>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              <Typography variant="h4" sx={{ mt: 0.75 }} noWrap title={value}>
                {value}
              </Typography>
            </Box>
            <Box
              sx={{
                width: 46,
                height: 46,
                flex: '0 0 auto',
                borderRadius: 2.5,
                display: 'grid',
                placeItems: 'center',
                bgcolor: alpha(color, 0.12),
                color,
              }}
            >
              <Icon fontSize="small" />
            </Box>
          </Stack>
          <Typography variant="caption" color="text.secondary">
            {hint}
          </Typography>
        </CardContent>
      </Card>
    </Grid>
  );
}

function SalesTrendChart({
  data,
  locale,
  emptyLabel,
  ariaLabel,
  currencyLabel,
}: {
  data: DashboardDailyMetric[];
  locale: string;
  emptyLabel: string;
  ariaLabel: string;
  currencyLabel: string;
}) {
  const width = 760;
  const height = 250;
  const paddingX = 28;
  const paddingY = 24;
  const values = data.flatMap((item) => [Number(item.sales_syp), Number(item.cash_collected_syp)]);
  const maxValue = Math.max(...values, 1);
  const x = (index: number) =>
    data.length <= 1 ? width / 2 : paddingX + (index / (data.length - 1)) * (width - paddingX * 2);
  const y = (value: number) => height - paddingY - (value / maxValue) * (height - paddingY * 2);
  const salesPoints = data
    .map((item, index) => `${x(index)},${y(Number(item.sales_syp))}`)
    .join(' ');
  const collectedPoints = data
    .map((item, index) => `${x(index)},${y(Number(item.cash_collected_syp))}`)
    .join(' ');
  const hasData = values.some((value) => value > 0);

  if (!data.length || !hasData) {
    return (
      <Stack sx={{ height: 250, alignItems: 'center', justifyContent: 'center' }} spacing={1}>
        <QueryStatsRoundedIcon color="disabled" sx={{ fontSize: 44 }} />
        <Typography color="text.secondary">{emptyLabel}</Typography>
      </Stack>
    );
  }

  const labelIndexes = Array.from(new Set([0, Math.floor((data.length - 1) / 2), data.length - 1]));
  return (
    <Box sx={{ width: '100%', overflowX: 'auto' }}>
      <Box
        component="svg"
        role="img"
        aria-label={ariaLabel}
        viewBox={`0 0 ${width} ${height + 30}`}
        sx={{ width: '100%', minWidth: 620, display: 'block' }}
      >
        <defs>
          <linearGradient id="sales-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#22B3A4" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#22B3A4" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.25, 0.5, 0.75, 1].map((step) => {
          const lineY = paddingY + step * (height - paddingY * 2);
          return (
            <line
              key={step}
              x1={paddingX}
              x2={width - paddingX}
              y1={lineY}
              y2={lineY}
              stroke="currentColor"
              strokeOpacity="0.09"
            />
          );
        })}
        <polygon
          points={`${paddingX},${height - paddingY} ${salesPoints} ${width - paddingX},${height - paddingY}`}
          fill="url(#sales-area)"
        />
        <polyline
          points={salesPoints}
          fill="none"
          stroke="#22B3A4"
          strokeWidth="4"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        <polyline
          points={collectedPoints}
          fill="none"
          stroke="#8B6EC1"
          strokeWidth="3"
          strokeDasharray="8 7"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        {data.map((item, index) => (
          <circle key={item.date} cx={x(index)} cy={y(Number(item.sales_syp))} r="4" fill="#22B3A4">
            <title>{`${formatShortDate(item.date, locale)} — ${formatSyp(item.sales_syp, locale, currencyLabel)}`}</title>
          </circle>
        ))}
        {labelIndexes.map((index) => (
          <text
            key={data[index]?.date}
            x={x(index)}
            y={height + 15}
            textAnchor="middle"
            fill="currentColor"
            opacity="0.58"
            fontSize="12"
          >
            {formatShortDate(data[index]?.date ?? '', locale)}
          </text>
        ))}
      </Box>
    </Box>
  );
}

function ChartLegend({
  color,
  label,
  dashed = false,
}: {
  color: string;
  label: string;
  dashed?: boolean;
}) {
  return (
    <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
      <Box sx={{ width: 20, borderTop: `3px ${dashed ? 'dashed' : 'solid'} ${color}` }} />
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
    </Stack>
  );
}

function StatusRow({
  label,
  value,
  color,
  locale,
}: {
  label: string;
  value: number;
  color: string;
  locale: string;
}) {
  return (
    <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: color }} />
        <Typography variant="body2">{label}</Typography>
      </Stack>
      <Typography variant="subtitle2">{formatNumber(value, locale)}</Typography>
    </Stack>
  );
}

function RankingCard({
  title,
  emptyLabel,
  rows,
  locale,
  isArabic,
  currencyLabel,
  icon,
}: {
  title: string;
  emptyLabel: string;
  rows: DashboardRankedMetric[];
  locale: string;
  isArabic: boolean;
  currencyLabel: string;
  icon: ReactNode;
}) {
  const maxSales = Math.max(...rows.map((row) => Number(row.sales_syp)), 1);
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Stack
          direction="row"
          sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 2 }}
        >
          <Typography variant="h5">{title}</Typography>
          <Box sx={{ color: 'primary.main' }}>{icon}</Box>
        </Stack>
        {rows.length ? (
          <Stack divider={<Divider flexItem />}>
            {rows.map((row, index) => {
              const name = isArabic ? row.name_ar : row.name_en;
              return (
                <Box key={`${row.name_ar}-${row.name_en}`} sx={{ py: 1.25 }}>
                  <Stack direction="row" sx={{ justifyContent: 'space-between', gap: 2 }}>
                    <Stack direction="row" spacing={1} sx={{ minWidth: 0 }}>
                      <Typography variant="caption" color="text.secondary">
                        {formatNumber(index + 1, locale)}
                      </Typography>
                      <Typography variant="subtitle2" noWrap title={name}>
                        {name}
                      </Typography>
                    </Stack>
                    <Typography variant="body2" sx={{ whiteSpace: 'nowrap' }}>
                      {formatSyp(row.sales_syp, locale, currencyLabel)}
                    </Typography>
                  </Stack>
                  <LinearProgress
                    variant="determinate"
                    value={(Number(row.sales_syp) / maxSales) * 100}
                    sx={{ mt: 1, height: 5, borderRadius: 99 }}
                  />
                </Box>
              );
            })}
          </Stack>
        ) : (
          <Typography color="text.secondary" sx={{ py: 4, textAlign: 'center' }}>
            {emptyLabel}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
}

function OverviewCard({
  title,
  subtitle,
  icon,
  rows,
  warning = false,
}: {
  title: string;
  subtitle: string;
  icon: ReactNode;
  rows: Array<[string, string]>;
  warning?: boolean;
}) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <Box>
            <Typography variant="h5">{title}</Typography>
            <Typography variant="body2" color="text.secondary">
              {subtitle}
            </Typography>
          </Box>
          <Box sx={{ color: warning ? 'warning.main' : 'primary.main' }}>
            {warning ? <WarningAmberRoundedIcon /> : icon}
          </Box>
        </Stack>
        <Stack divider={<Divider flexItem />} sx={{ mt: 2 }}>
          {rows.map(([label, value]) => (
            <Stack
              key={label}
              direction="row"
              sx={{ py: 1.15, justifyContent: 'space-between', gap: 2 }}
            >
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              <Typography variant="subtitle2" sx={{ textAlign: 'end' }}>
                {value}
              </Typography>
            </Stack>
          ))}
        </Stack>
      </CardContent>
    </Card>
  );
}

function DashboardSkeleton() {
  return (
    <Stack spacing={3} aria-label="loading dashboard">
      <Grid container spacing={2}>
        {Array.from({ length: 4 }, (_, index) => (
          <Grid key={index} size={{ xs: 12, sm: 6, xl: 3 }}>
            <Card>
              <CardContent>
                <Skeleton width="45%" />
                <Skeleton width="70%" height={36} />
                <Skeleton width="55%" />
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>
      <Grid container spacing={3}>
        <Grid size={{ xs: 12, xl: 8 }}>
          <Card>
            <CardContent>
              <Skeleton width="30%" height={28} />
              <Skeleton height={250} />
            </CardContent>
          </Card>
        </Grid>
        <Grid size={{ xs: 12, xl: 4 }}>
          <Card>
            <CardContent>
              <Skeleton width="45%" height={28} />
              <Skeleton count={4} height={38} />
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Stack>
  );
}

function localIsoDate(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, '0');
  const day = String(value.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function firstDayOfMonth(): Date {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), 1);
}

function formatNumber(value: number, locale: string): string {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value);
}

function formatSyp(value: string, locale: string, suffix: string): string {
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(Number(value))} ${suffix}`;
}

function formatUsd(value: string, locale: string, suffix: string): string {
  return `${new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 4 }).format(Number(value))} ${suffix}`;
}

function formatDateRange(dateFrom: string, dateTo: string, locale: string): string {
  if (dateFrom === dateTo) return formatShortDate(dateFrom, locale);
  return `${formatShortDate(dateFrom, locale)} — ${formatShortDate(dateTo, locale)}`;
}

function formatShortDate(value: string, locale: string): string {
  const date = new Date(`${value}T12:00:00`);
  return new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' }).format(date);
}

function formatDateTime(value: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(value),
  );
}
