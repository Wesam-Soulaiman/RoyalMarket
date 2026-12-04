import AddRoundedIcon from '@mui/icons-material/AddRounded';
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import PaidOutlinedIcon from '@mui/icons-material/PaidOutlined';
import PointOfSaleOutlinedIcon from '@mui/icons-material/PointOfSaleOutlined';
import ReceiptLongOutlinedIcon from '@mui/icons-material/ReceiptLongOutlined';
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import StorefrontOutlinedIcon from '@mui/icons-material/StorefrontOutlined';
import SyncAltRoundedIcon from '@mui/icons-material/SyncAltRounded';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Pagination,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  normalizeApiError,
  posApi,
  type POSRegister,
  type POSReportExportFormat,
  type POSReportPeriodPreset,
  type POSSale,
  type POSShift,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query';
import { useDeferredValue, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { posAppUrl } from '@/app/config';
import { useCurrentUser } from '@/features/auth/useAuth';
import POSRegisterDialog from '@/features/pos/POSRegisterDialog';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;

type Section = 'overview' | 'registers' | 'shifts' | 'sales';

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export default function POSManagementPage() {
  const { t, i18n } = useTranslation('pos');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canViewOperations = hasPermission(membership, 'pos.view');
  const canManage = hasPermission(membership, 'pos.manage_registers');
  const canViewReports = hasPermission(membership, 'reports.view_sales');
  const canSell = hasPermission(membership, 'pos.sell');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const locale = isArabic ? 'ar-SY' : 'en-US';
  const [section, setSection] = useState<Section>(canViewReports ? 'overview' : 'registers');
  const [formTarget, setFormTarget] = useState<POSRegister | 'new' | null>(null);

  const availableSections = (
    [
      canViewReports ? 'overview' : null,
      canViewOperations ? 'registers' : null,
      canViewOperations ? 'shifts' : null,
      canViewReports ? 'sales' : null,
    ] as Array<Section | null>
  ).filter((item): item is Section => item !== null);
  const activeSection = availableSections.includes(section) ? section : availableSections[0];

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
            <PointOfSaleOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 820 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        <Stack direction="row" spacing={1}>
          {canManage ? (
            <Button
              variant="contained"
              startIcon={<AddRoundedIcon />}
              onClick={() => setFormTarget('new')}
            >
              {t('registers.add')}
            </Button>
          ) : null}
          {canSell ? (
            <Button
              component="a"
              href={posAppUrl}
              target="_blank"
              rel="noreferrer"
              variant="outlined"
              startIcon={<StorefrontOutlinedIcon />}
            >
              {t('openCashier')}
            </Button>
          ) : null}
        </Stack>
      </Stack>

      <Card>
        <Tabs
          value={activeSection}
          onChange={(_event, value: Section) => setSection(value)}
          variant="scrollable"
          scrollButtons="auto"
          sx={{ px: 1.5, borderBottom: 1, borderColor: 'divider' }}
        >
          {availableSections.map((item) => (
            <Tab key={item} value={item} label={t(`tabs.${item}`)} />
          ))}
        </Tabs>
      </Card>

      {activeSection === 'overview' ? (
        <OverviewSection organizationId={organizationId} locale={locale} />
      ) : null}
      {activeSection === 'registers' ? (
        <RegistersSection
          organizationId={organizationId}
          isArabic={isArabic}
          canManage={canManage}
          onEdit={setFormTarget}
        />
      ) : null}
      {activeSection === 'shifts' ? (
        <ShiftsSection organizationId={organizationId} locale={locale} isArabic={isArabic} />
      ) : null}
      {activeSection === 'sales' ? (
        <SalesSection organizationId={organizationId} locale={locale} />
      ) : null}

      {formTarget ? (
        <POSRegisterDialog
          organizationId={organizationId}
          register={formTarget === 'new' ? undefined : formTarget}
          onClose={() => setFormTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function OverviewSection({ organizationId, locale }: { organizationId: string; locale: string }) {
  const { t, i18n } = useTranslation('pos');
  const [period, setPeriod] = useState<POSReportPeriodPreset>('month');
  const [dateFrom, setDateFrom] = useState(() => localIsoDate(firstDayOfMonth()));
  const [dateTo, setDateTo] = useState(() => localIsoDate(new Date()));
  const validRange = period !== 'custom' || Boolean(dateFrom && dateTo && dateFrom <= dateTo);
  const query = useQuery({
    queryKey: ['pos-admin', organizationId, 'report', period, dateFrom, dateTo],
    queryFn: () =>
      posApi.getAdminReport(organizationId, {
        period,
        ...(period === 'custom' ? { date_from: dateFrom, date_to: dateTo } : {}),
      }),
    enabled: Boolean(organizationId) && validRange,
  });
  const totals = query.data?.totals;
  const exportMutation = useMutation({
    mutationFn: (format: POSReportExportFormat) =>
      posApi.downloadAdminReport(organizationId, {
        period,
        file_format: format,
        language: i18n.resolvedLanguage === 'en' ? 'en' : 'ar',
        ...(period === 'custom' ? { date_from: dateFrom, date_to: dateTo } : {}),
      }),
    onSuccess: (blob, format) => {
      const reportPeriod = query.data?.period;
      const periodSuffix = reportPeriod
        ? `${reportPeriod.date_from}-to-${reportPeriod.date_to}`
        : localIsoDate(new Date());
      saveBlob(blob, `royal-market-pos-report-${periodSuffix}.${format}`);
      toast.success(t('export.success'));
    },
    onError: () => toast.error(t('export.error')),
  });

  return (
    <Stack spacing={2.5}>
      <Stack
        direction={{ xs: 'column', lg: 'row' }}
        spacing={1.5}
        sx={{ alignItems: { lg: 'flex-end' }, justifyContent: 'space-between' }}
      >
        <Box>
          <Typography variant="h5">{t('overview.title')}</Typography>
          <Typography color="text.secondary">{t('overview.subtitle')}</Typography>
        </Box>
        <Stack spacing={1} sx={{ alignItems: { lg: 'flex-end' } }}>
          <ToggleButtonGroup
            exclusive
            size="small"
            value={period}
            onChange={(_event, value: POSReportPeriodPreset | null) => value && setPeriod(value)}
          >
            {(['today', 'week', 'month', 'custom'] as const).map((value) => (
              <ToggleButton key={value} value={value}>
                {t(`period.${value}`)}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
          {period === 'custom' ? (
            <Stack direction="row" spacing={1}>
              <TextField
                type="date"
                size="small"
                label={t('period.from')}
                value={dateFrom}
                onChange={(event) => setDateFrom(event.target.value)}
                slotProps={{ inputLabel: { shrink: true } }}
              />
              <TextField
                type="date"
                size="small"
                label={t('period.to')}
                value={dateTo}
                onChange={(event) => setDateTo(event.target.value)}
                error={!validRange}
                slotProps={{ inputLabel: { shrink: true } }}
              />
            </Stack>
          ) : null}
          <Stack direction="row" spacing={1}>
            <Button
              size="small"
              variant="outlined"
              startIcon={<DownloadOutlinedIcon />}
              disabled={!validRange || exportMutation.isPending}
              onClick={() => exportMutation.mutate('xlsx')}
            >
              {exportMutation.isPending && exportMutation.variables === 'xlsx'
                ? t('export.exporting')
                : t('export.excel')}
            </Button>
            <Button
              size="small"
              variant="outlined"
              color="error"
              startIcon={<PictureAsPdfOutlinedIcon />}
              disabled={!validRange || exportMutation.isPending}
              onClick={() => exportMutation.mutate('pdf')}
            >
              {exportMutation.isPending && exportMutation.variables === 'pdf'
                ? t('export.exporting')
                : t('export.pdf')}
            </Button>
          </Stack>
        </Stack>
      </Stack>

      {query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : null}
      <Grid container spacing={2}>
        <MetricCard
          label={t('metrics.netSales')}
          value={totals ? formatSyp(totals.net_sales_syp, locale, t('currency')) : undefined}
          hint={
            totals
              ? t('metrics.grossHint', {
                  value: formatSyp(totals.gross_sales_syp, locale, t('currency')),
                })
              : undefined
          }
          loading={query.isLoading}
          icon={<PaidOutlinedIcon />}
          color="#22B3A4"
        />
        <MetricCard
          label={t('metrics.salesCount')}
          value={totals ? formatNumber(totals.sale_count, locale) : undefined}
          hint={
            totals
              ? t('metrics.averageHint', {
                  value: formatSyp(totals.average_sale_syp, locale, t('currency')),
                })
              : undefined
          }
          loading={query.isLoading}
          icon={<ReceiptLongOutlinedIcon />}
          color="#3E7CC4"
        />
        <MetricCard
          label={t('metrics.refunds')}
          value={totals ? formatSyp(totals.refunds_syp, locale, t('currency')) : undefined}
          hint={
            totals
              ? t('metrics.discountHint', {
                  value: formatSyp(totals.discounts_syp, locale, t('currency')),
                })
              : undefined
          }
          loading={query.isLoading}
          icon={<SyncAltRoundedIcon />}
          color="#D36F73"
        />
        <MetricCard
          label={t('metrics.openShifts')}
          value={totals ? formatNumber(totals.open_shift_count, locale) : undefined}
          hint={
            totals
              ? t('metrics.registerHint', {
                  active: totals.active_register_count,
                  total: totals.register_count,
                })
              : undefined
          }
          loading={query.isLoading}
          icon={<PointOfSaleOutlinedIcon />}
          color="#8B6EC1"
        />
      </Grid>

      <Card>
        <CardContent>
          <Stack spacing={2}>
            <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <Box>
                <Typography variant="h6">{t('overview.byRegister')}</Typography>
                <Typography variant="body2" color="text.secondary">
                  {t('overview.byRegisterHint')}
                </Typography>
              </Box>
              {totals ? (
                <Chip
                  label={t('overview.cashDifference', {
                    value: formatSyp(totals.cash_difference_syp, locale, t('currency')),
                  })}
                  color={Number(totals.cash_difference_syp) === 0 ? 'success' : 'warning'}
                  variant="outlined"
                />
              ) : null}
            </Stack>
            {query.isLoading ? (
              <Skeleton height={180} borderRadius={16} />
            ) : (query.data?.by_register.length ?? 0) === 0 ? (
              <EmptyState>{t('overview.noRegisters')}</EmptyState>
            ) : (
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('table.register')}</TableCell>
                      <TableCell>{t('table.salesCount')}</TableCell>
                      <TableCell>{t('table.grossSales')}</TableCell>
                      <TableCell>{t('table.refunds')}</TableCell>
                      <TableCell>{t('table.netSales')}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {query.data?.by_register.map((row) => (
                      <TableRow key={row.register_id} hover>
                        <TableCell>
                          <Typography sx={{ fontWeight: 700 }}>{row.code}</Typography>
                          <Typography variant="caption" color="text.secondary">
                            {row.name_ar}
                          </Typography>
                        </TableCell>
                        <TableCell>{formatNumber(row.sale_count, locale)}</TableCell>
                        <TableCell>
                          {formatSyp(row.gross_sales_syp, locale, t('currency'))}
                        </TableCell>
                        <TableCell>{formatSyp(row.refunds_syp, locale, t('currency'))}</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>
                          {formatSyp(row.net_sales_syp, locale, t('currency'))}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </Stack>
        </CardContent>
      </Card>
    </Stack>
  );
}

function RegistersSection({
  organizationId,
  isArabic,
  canManage,
  onEdit,
}: {
  organizationId: string;
  isArabic: boolean;
  canManage: boolean;
  onEdit: (register: POSRegister) => void;
}) {
  const { t } = useTranslation('pos');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const query = useQuery({
    queryKey: ['pos-admin', organizationId, 'registers', page, deferredSearch],
    queryFn: () =>
      posApi.getAdminRegisters(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const pageCount = Math.max(1, Math.ceil((query.data?.count ?? 0) / PAGE_SIZE));

  return (
    <Card sx={{ position: 'relative' }}>
      {query.isFetching && !query.isLoading ? <LinearProgress sx={progressStyle} /> : null}
      <CardContent>
        <Stack spacing={2}>
          {!canManage ? <Alert severity="info">{t('registers.readOnly')}</Alert> : null}
          <TextField
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
            placeholder={t('registers.search')}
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
          {query.isError ? (
            <QueryError error={query.error} onRetry={() => void query.refetch()} />
          ) : null}
          {query.isLoading ? (
            <Grid container spacing={2}>
              {Array.from({ length: 3 }, (_, index) => (
                <Grid key={index} size={{ xs: 12, md: 6, xl: 4 }}>
                  <Skeleton height={175} borderRadius={18} />
                </Grid>
              ))}
            </Grid>
          ) : query.data?.results.length === 0 ? (
            <EmptyState>{t('registers.empty')}</EmptyState>
          ) : (
            <Grid container spacing={2}>
              {query.data?.results.map((register) => (
                <Grid key={register.id} size={{ xs: 12, md: 6, xl: 4 }}>
                  <Card
                    variant="outlined"
                    data-testid="pos-register-card"
                    data-register-code={register.code}
                    sx={{ height: '100%', opacity: register.is_active ? 1 : 0.65 }}
                  >
                    <CardContent>
                      <Stack spacing={1.5}>
                        <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
                          <Box>
                            <Typography
                              variant="overline"
                              color="primary.main"
                              sx={{ fontWeight: 800 }}
                            >
                              {register.code}
                            </Typography>
                            <Typography variant="h6">
                              {isArabic ? register.name_ar : register.name_en}
                            </Typography>
                          </Box>
                          {canManage ? (
                            <Tooltip title={t('actions.edit')}>
                              <IconButton onClick={() => onEdit(register)}>
                                <EditOutlinedIcon />
                              </IconButton>
                            </Tooltip>
                          ) : null}
                        </Stack>
                        <Stack direction="row" spacing={0.75} sx={{ flexWrap: 'wrap', gap: 0.5 }}>
                          <Chip
                            size="small"
                            color={register.is_active ? 'success' : 'default'}
                            label={t(register.is_active ? 'status.active' : 'status.inactive')}
                          />
                          <Chip
                            size="small"
                            variant="outlined"
                            label={isArabic ? register.branch_name_ar : register.branch_name_en}
                          />
                        </Stack>
                        <Typography variant="body2" color="text.secondary">
                          {t('registers.warehouse')}:{' '}
                          {isArabic ? register.warehouse_name_ar : register.warehouse_name_en}
                        </Typography>
                      </Stack>
                    </CardContent>
                  </Card>
                </Grid>
              ))}
            </Grid>
          )}
          {pageCount > 1 ? (
            <Pagination
              page={page}
              count={pageCount}
              onChange={(_event, value) => setPage(value)}
            />
          ) : null}
        </Stack>
      </CardContent>
    </Card>
  );
}

function ShiftsSection({
  organizationId,
  locale,
  isArabic,
}: {
  organizationId: string;
  locale: string;
  isArabic: boolean;
}) {
  const { t } = useTranslation('pos');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [status, setStatus] = useState<'all' | 'open' | 'closed'>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const query = useQuery({
    queryKey: [
      'pos-admin',
      organizationId,
      'shifts',
      page,
      deferredSearch,
      status,
      dateFrom,
      dateTo,
    ],
    queryFn: () =>
      posApi.getAdminShifts(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(status !== 'all' ? { status } : {}),
        ...(dateFrom ? { date_from: dateFrom } : {}),
        ...(dateTo ? { date_to: dateTo } : {}),
      }),
    enabled: Boolean(organizationId) && !(dateFrom && dateTo && dateFrom > dateTo),
    placeholderData: keepPreviousData,
  });

  return (
    <PagedTableCard
      loading={query.isLoading}
      fetching={query.isFetching}
      error={query.error}
      count={query.data?.count ?? 0}
      page={page}
      onPageChange={setPage}
      onRetry={() => void query.refetch()}
      filters={
        <Grid container spacing={1.5}>
          <Grid size={{ xs: 12, lg: 5 }}>
            <SearchField
              value={search}
              onChange={(value) => {
                setSearch(value);
                setPage(1);
              }}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.5 }}>
            <TextField
              select
              label={t('filters.status')}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as typeof status);
                setPage(1);
              }}
            >
              {(['all', 'open', 'closed'] as const).map((value) => (
                <MenuItem key={value} value={value}>
                  {t(`status.${value}`)}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.25 }}>
            <TextField
              type="date"
              label={t('period.from')}
              value={dateFrom}
              onChange={(event) => {
                setDateFrom(event.target.value);
                setPage(1);
              }}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.25 }}>
            <TextField
              type="date"
              label={t('period.to')}
              value={dateTo}
              onChange={(event) => {
                setDateTo(event.target.value);
                setPage(1);
              }}
              error={Boolean(dateFrom && dateTo && dateFrom > dateTo)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
        </Grid>
      }
      empty={t('shifts.empty')}
    >
      {(query.data?.results ?? []).map((shift) => (
        <ShiftRow key={shift.id} shift={shift} locale={locale} isArabic={isArabic} />
      ))}
    </PagedTableCard>
  );
}

function SalesSection({ organizationId, locale }: { organizationId: string; locale: string }) {
  const { t } = useTranslation('pos');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [status, setStatus] = useState<'all' | POSSale['status']>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const query = useQuery({
    queryKey: [
      'pos-admin',
      organizationId,
      'sales',
      page,
      deferredSearch,
      status,
      dateFrom,
      dateTo,
    ],
    queryFn: () =>
      posApi.getAdminSales(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(status !== 'all' ? { status } : {}),
        ...(dateFrom ? { date_from: dateFrom } : {}),
        ...(dateTo ? { date_to: dateTo } : {}),
      }),
    enabled: Boolean(organizationId) && !(dateFrom && dateTo && dateFrom > dateTo),
    placeholderData: keepPreviousData,
  });

  return (
    <PagedTableCard
      loading={query.isLoading}
      fetching={query.isFetching}
      error={query.error}
      count={query.data?.count ?? 0}
      page={page}
      onPageChange={setPage}
      onRetry={() => void query.refetch()}
      filters={
        <Grid container spacing={1.5}>
          <Grid size={{ xs: 12, lg: 5 }}>
            <SearchField
              value={search}
              onChange={(value) => {
                setSearch(value);
                setPage(1);
              }}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.5 }}>
            <TextField
              select
              label={t('filters.status')}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as typeof status);
                setPage(1);
              }}
            >
              {(['all', 'completed', 'partially_refunded', 'refunded'] as const).map((value) => (
                <MenuItem key={value} value={value}>
                  {t(`status.${value}`)}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.25 }}>
            <TextField
              type="date"
              label={t('period.from')}
              value={dateFrom}
              onChange={(event) => {
                setDateFrom(event.target.value);
                setPage(1);
              }}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4, lg: 2.25 }}>
            <TextField
              type="date"
              label={t('period.to')}
              value={dateTo}
              onChange={(event) => {
                setDateTo(event.target.value);
                setPage(1);
              }}
              error={Boolean(dateFrom && dateTo && dateFrom > dateTo)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Grid>
        </Grid>
      }
      empty={t('sales.empty')}
    >
      {(query.data?.results ?? []).map((sale) => (
        <SaleRow key={sale.id} sale={sale} locale={locale} />
      ))}
    </PagedTableCard>
  );
}

function PagedTableCard({
  loading,
  fetching,
  error,
  count,
  page,
  onPageChange,
  onRetry,
  filters,
  empty,
  children,
}: {
  loading: boolean;
  fetching: boolean;
  error: unknown;
  count: number;
  page: number;
  onPageChange: (page: number) => void;
  onRetry: () => void;
  filters: ReactNode;
  empty: string;
  children: ReactNode;
}) {
  const pageCount = Math.max(1, Math.ceil(count / PAGE_SIZE));
  return (
    <Card sx={{ position: 'relative' }}>
      {fetching && !loading ? <LinearProgress sx={progressStyle} /> : null}
      <CardContent>
        <Stack spacing={2}>
          {filters}
          {error ? <QueryError error={error} onRetry={onRetry} /> : null}
          {loading ? (
            <Skeleton height={280} borderRadius={16} />
          ) : count === 0 ? (
            <EmptyState>{empty}</EmptyState>
          ) : (
            <Stack spacing={1.25}>{children}</Stack>
          )}
          {pageCount > 1 ? (
            <Pagination
              page={page}
              count={pageCount}
              onChange={(_event, value) => onPageChange(value)}
            />
          ) : null}
        </Stack>
      </CardContent>
    </Card>
  );
}

function ShiftRow({
  shift,
  locale,
  isArabic,
}: {
  shift: POSShift;
  locale: string;
  isArabic: boolean;
}) {
  const { t } = useTranslation('pos');
  return (
    <Card variant="outlined">
      <CardContent>
        <Grid container spacing={1.5} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 3 }}>
            <Typography sx={{ fontWeight: 800 }}>{shift.register_code}</Typography>
            <Typography variant="body2" color="text.secondary">
              {isArabic ? shift.register_name_ar : shift.register_name_en}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.5 }}>
            <Typography sx={{ fontWeight: 700 }}>
              {shift.cashier_name || shift.cashier_code}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {shift.cashier_code}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2 }}>
            <Chip
              size="small"
              color={shift.status === 'open' ? 'success' : 'default'}
              label={t(`status.${shift.status}`)}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2.5 }}>
            <Typography variant="body2" color="text.secondary">
              {t('shifts.expectedCash')}
            </Typography>
            <Typography sx={{ fontWeight: 700 }}>
              {formatSyp(shift.expected_cash_syp, locale, t('currency'))}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2 }}>
            <Typography variant="body2" color="text.secondary">
              {t('shifts.openedAt')}
            </Typography>
            <Typography variant="body2">{formatDateTime(shift.opened_at, locale)}</Typography>
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  );
}

function SaleRow({ sale, locale }: { sale: POSSale; locale: string }) {
  const { t } = useTranslation('pos');
  return (
    <Card variant="outlined">
      <CardContent>
        <Grid container spacing={1.5} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 2.5 }}>
            <Typography sx={{ fontWeight: 800 }} dir="ltr">
              {sale.sale_number}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {formatDateTime(sale.completed_at, locale)}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2 }}>
            <Typography sx={{ fontWeight: 700 }}>{sale.register_code}</Typography>
            <Typography variant="caption" color="text.secondary">
              {sale.cashier_name}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 2 }}>
            <Chip
              size="small"
              color={
                sale.status === 'completed'
                  ? 'success'
                  : sale.status === 'refunded'
                    ? 'error'
                    : 'warning'
              }
              label={t(`status.${sale.status}`)}
            />
          </Grid>
          <Grid size={{ xs: 12, sm: 4, md: 2 }}>
            <Typography variant="body2" color="text.secondary">
              {t('sales.total')}
            </Typography>
            <Typography sx={{ fontWeight: 700 }}>
              {formatSyp(sale.total_syp, locale, t('currency'))}
            </Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 4, md: 1.75 }}>
            <Typography variant="body2" color="text.secondary">
              {t('sales.refunded')}
            </Typography>
            <Typography>{formatSyp(sale.refunded_syp, locale, t('currency'))}</Typography>
          </Grid>
          <Grid size={{ xs: 12, sm: 4, md: 1.75 }}>
            <Typography variant="body2" color="text.secondary">
              {t('sales.lines')}
            </Typography>
            <Typography>{formatNumber(sale.lines.length, locale)}</Typography>
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  );
}

function SearchField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const { t } = useTranslation('pos');
  return (
    <TextField
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={t('filters.search')}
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
  );
}

function MetricCard({
  label,
  value,
  hint,
  loading,
  icon,
  color,
}: {
  label: string;
  value?: string | undefined;
  hint?: string | undefined;
  loading: boolean;
  icon: ReactNode;
  color: string;
}) {
  return (
    <Grid size={{ xs: 12, sm: 6, xl: 3 }}>
      <Card sx={{ height: '100%' }}>
        <CardContent>
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
            <Box
              sx={{
                width: 44,
                height: 44,
                borderRadius: 2.5,
                display: 'grid',
                placeItems: 'center',
                bgcolor: alpha(color, 0.12),
                color,
              }}
            >
              {icon}
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              {loading ? (
                <Skeleton width={120} height={28} />
              ) : (
                <Typography variant="h5">{value}</Typography>
              )}
              {hint ? (
                <Typography variant="caption" color="text.secondary">
                  {hint}
                </Typography>
              ) : null}
            </Box>
          </Stack>
        </CardContent>
      </Card>
    </Grid>
  );
}

function QueryError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const { t } = useTranslation('pos');
  const message = normalizeApiError(error).message;
  return (
    <Alert severity="error" action={<Button onClick={onRetry}>{t('actions.retry')}</Button>}>
      {message || t('loadError')}
    </Alert>
  );
}

function EmptyState({ children }: { children: ReactNode }) {
  return (
    <Stack spacing={1} sx={{ py: 6, alignItems: 'center', textAlign: 'center' }}>
      <PointOfSaleOutlinedIcon color="disabled" sx={{ fontSize: 52 }} />
      <Typography color="text.secondary">{children}</Typography>
    </Stack>
  );
}

const progressStyle = { position: 'absolute', insetInline: 0, top: 0 } as const;

function formatNumber(value: number, locale: string): string {
  return new Intl.NumberFormat(locale).format(value);
}

function formatSyp(value: string, locale: string, currency: string): string {
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(Number(value))} ${currency}`;
}

function formatDateTime(value: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(value),
  );
}

function firstDayOfMonth(): Date {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), 1);
}

function localIsoDate(value: Date): string {
  const offset = value.getTimezoneOffset();
  return new Date(value.getTime() - offset * 60_000).toISOString().slice(0, 10);
}
