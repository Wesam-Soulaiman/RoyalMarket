import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined';
import EventBusyOutlinedIcon from '@mui/icons-material/EventBusyOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import TuneOutlinedIcon from '@mui/icons-material/TuneOutlined';
import WarningAmberRoundedIcon from '@mui/icons-material/WarningAmberRounded';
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
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Pagination,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  inventoryApi,
  normalizeApiError,
  type InventoryBalance,
  type InventoryExpiryFilter,
  type InventoryStockStatus,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import { DatePickerInput } from '@/components/inputs/DatePickerInput';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const INVENTORY_PAGE_SIZE = 20;

export default function InventoryPage() {
  const { t, i18n } = useTranslation('inventory');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canAdjust = hasPermission(membership, 'inventory.adjust');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [stockStatus, setStockStatus] = useState<InventoryStockStatus>('all');
  const [expiry, setExpiry] = useState<InventoryExpiryFilter>('all');
  const [adjustTarget, setAdjustTarget] = useState<InventoryBalance | null>(null);
  const [settingsTarget, setSettingsTarget] = useState<InventoryBalance | null>(null);
  const [historyTarget, setHistoryTarget] = useState<InventoryBalance | null>(null);

  const inventoryRootKey = ['inventory', organizationId] as const;
  const balanceQuery = useQuery({
    queryKey: [...inventoryRootKey, 'balances', page, deferredSearch, stockStatus, expiry],
    queryFn: () =>
      inventoryApi.getBalances(organizationId, {
        page,
        page_size: INVENTORY_PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(stockStatus !== 'all' ? { stock_status: stockStatus } : {}),
        ...(expiry !== 'all' ? { expiry } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const summaryQuery = useQuery({
    queryKey: [...inventoryRootKey, 'summary'],
    queryFn: () => inventoryApi.getSummary(organizationId),
    enabled: Boolean(organizationId),
  });

  const balances = balanceQuery.data?.results ?? [];
  const totalCount = balanceQuery.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(totalCount / INVENTORY_PAGE_SIZE));
  const hasFilters = Boolean(deferredSearch.trim()) || stockStatus !== 'all' || expiry !== 'all';

  return (
    <Stack spacing={3}>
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

      {!canAdjust ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Grid container spacing={2}>
        <SummaryCard
          label={t('totalVariants')}
          value={summaryQuery.data?.total}
          hint={t('inStockHint', { count: summaryQuery.data?.in_stock ?? 0 })}
          color="primary"
          loading={summaryQuery.isLoading}
          icon={<Inventory2OutlinedIcon />}
        />
        <SummaryCard
          label={t('lowStock')}
          value={summaryQuery.data?.low_stock}
          hint={t('requiresAttention')}
          color="warning"
          loading={summaryQuery.isLoading}
          icon={<WarningAmberRoundedIcon />}
        />
        <SummaryCard
          label={t('outOfStock')}
          value={summaryQuery.data?.out_of_stock}
          hint={t('hiddenFromCustomers')}
          color="error"
          loading={summaryQuery.isLoading}
          icon={<EventBusyOutlinedIcon />}
        />
        <SummaryCard
          label={t('expiringSoon')}
          value={summaryQuery.data?.expiring_soon}
          hint={t('withinThirtyDays')}
          color="info"
          loading={summaryQuery.isLoading}
          icon={<EventBusyOutlinedIcon />}
        />
      </Grid>

      <Card sx={{ position: 'relative' }}>
        {balanceQuery.isFetching && !balanceQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Grid container spacing={1.5}>
              <Grid size={{ xs: 12, lg: 6 }}>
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
                <TextField
                  select
                  label={t('stockStatus')}
                  value={stockStatus}
                  onChange={(event) => {
                    setStockStatus(event.target.value as InventoryStockStatus);
                    setPage(1);
                  }}
                >
                  {(['all', 'in_stock', 'low_stock', 'out_of_stock'] as const).map((value) => (
                    <MenuItem key={value} value={value}>
                      {t(`status.${value}`)}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
              <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                <TextField
                  select
                  label={t('expiryFilter')}
                  value={expiry}
                  onChange={(event) => {
                    setExpiry(event.target.value as InventoryExpiryFilter);
                    setPage(1);
                  }}
                >
                  {(['all', 'expired', '7', '15', '30', 'none'] as const).map((value) => (
                    <MenuItem key={value} value={value}>
                      {t(`expiry.${value}`)}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>

            {balanceQuery.isLoading ? <InventoryTableSkeleton /> : null}
            {balanceQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void balanceQuery.refetch()}>
                    {t('retry')}
                  </Button>
                }
              >
                {t('loadError')}
              </Alert>
            ) : null}
            {balanceQuery.isSuccess && totalCount === 0 ? (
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
              </Stack>
            ) : null}

            {balances.length > 0 ? (
              <TableContainer>
                <Table sx={{ minWidth: 1120 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('product')}</TableCell>
                      <TableCell>{t('warehouse')}</TableCell>
                      <TableCell align="center">{t('onHand')}</TableCell>
                      <TableCell align="center">{t('reserved')}</TableCell>
                      <TableCell align="center">{t('available')}</TableCell>
                      <TableCell align="center">{t('threshold')}</TableCell>
                      <TableCell>{t('nearestExpiry')}</TableCell>
                      <TableCell>{t('stockStatus')}</TableCell>
                      <TableCell align="right">{t('actions')}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {balances.map((balance) => {
                      const productName = isArabic
                        ? balance.product_name_ar
                        : balance.product_name_en;
                      const variantName = isArabic
                        ? balance.variant_name_ar
                        : balance.variant_name_en;
                      const warehouseName = isArabic
                        ? balance.warehouse_name_ar
                        : balance.warehouse_name_en;
                      return (
                        <TableRow key={balance.id} hover>
                          <TableCell>
                            <Typography variant="subtitle2">{productName}</Typography>
                            <Typography variant="caption" color="text.secondary">
                              {variantName} · {balance.sku || t('noSku')}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2">{warehouseName}</Typography>
                            <Typography variant="caption" color="text.secondary">
                              {balance.warehouse_code}
                            </Typography>
                          </TableCell>
                          <QuantityCell value={balance.on_hand} language={language} />
                          <QuantityCell value={balance.reserved} language={language} />
                          <QuantityCell
                            value={balance.available}
                            language={language}
                            emphasis
                            color={balance.is_out_of_stock ? 'error.main' : undefined}
                          />
                          <QuantityCell value={balance.low_stock_threshold} language={language} />
                          <TableCell>
                            <ExpiryLabel balance={balance} language={language} t={t} />
                          </TableCell>
                          <TableCell>
                            <StockStatusChip balance={balance} t={t} />
                          </TableCell>
                          <TableCell align="right">
                            <Stack
                              direction="row"
                              spacing={0.25}
                              sx={{ justifyContent: 'flex-end' }}
                            >
                              {canAdjust ? (
                                <>
                                  <Tooltip title={t('adjustStock')}>
                                    <IconButton
                                      size="small"
                                      aria-label={t('adjustStock')}
                                      onClick={() => setAdjustTarget(balance)}
                                    >
                                      <EditNoteOutlinedIcon fontSize="small" />
                                    </IconButton>
                                  </Tooltip>
                                  <Tooltip title={t('editAlerts')}>
                                    <IconButton
                                      size="small"
                                      aria-label={t('editAlerts')}
                                      onClick={() => setSettingsTarget(balance)}
                                    >
                                      <TuneOutlinedIcon fontSize="small" />
                                    </IconButton>
                                  </Tooltip>
                                </>
                              ) : null}
                              <Tooltip title={t('viewHistory')}>
                                <IconButton
                                  size="small"
                                  aria-label={t('viewHistory')}
                                  onClick={() => setHistoryTarget(balance)}
                                >
                                  <HistoryOutlinedIcon fontSize="small" />
                                </IconButton>
                              </Tooltip>
                            </Stack>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </TableContainer>
            ) : null}

            {totalCount > INVENTORY_PAGE_SIZE ? (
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

      {adjustTarget ? (
        <AdjustmentDialog
          organizationId={organizationId}
          balance={adjustTarget}
          onClose={() => setAdjustTarget(null)}
          inventoryRootKey={inventoryRootKey}
        />
      ) : null}
      {settingsTarget ? (
        <SettingsDialog
          organizationId={organizationId}
          balance={settingsTarget}
          onClose={() => setSettingsTarget(null)}
          inventoryRootKey={inventoryRootKey}
        />
      ) : null}
      {historyTarget ? (
        <HistoryDialog
          organizationId={organizationId}
          balance={historyTarget}
          onClose={() => setHistoryTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function SummaryCard({
  label,
  value,
  hint,
  color,
  loading,
  icon,
}: {
  label: string;
  value: number | undefined;
  hint: string;
  color: 'primary' | 'warning' | 'error' | 'info';
  loading: boolean;
  icon: React.ReactNode;
}) {
  return (
    <Grid size={{ xs: 12, sm: 6, xl: 3 }}>
      <Card variant="outlined" sx={{ height: '100%' }}>
        <CardContent>
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
            <Box
              sx={{
                width: 44,
                height: 44,
                borderRadius: 2.5,
                display: 'grid',
                placeItems: 'center',
                bgcolor: (theme) => alpha(theme.palette[color].main, 0.12),
                color: `${color}.main`,
              }}
            >
              {icon}
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              {loading ? (
                <Skeleton width={65} height={34} />
              ) : (
                <Typography variant="h4">{value ?? 0}</Typography>
              )}
              <Typography variant="caption" color="text.secondary">
                {hint}
              </Typography>
            </Box>
          </Stack>
        </CardContent>
      </Card>
    </Grid>
  );
}

function QuantityCell({
  value,
  language,
  emphasis = false,
  color,
}: {
  value: string;
  language: string;
  emphasis?: boolean;
  color?: string | undefined;
}) {
  return (
    <TableCell align="center">
      <Typography variant={emphasis ? 'subtitle1' : 'body2'} color={color}>
        {formatQuantity(value, language)}
      </Typography>
    </TableCell>
  );
}

function StockStatusChip({
  balance,
  t,
}: {
  balance: InventoryBalance;
  t: ReturnType<typeof useTranslation<'inventory'>>['t'];
}) {
  if (balance.is_out_of_stock) {
    return <Chip size="small" color="error" label={t('status.out_of_stock')} />;
  }
  if (balance.is_low_stock) {
    return <Chip size="small" color="warning" label={t('status.low_stock')} />;
  }
  return <Chip size="small" color="success" variant="outlined" label={t('status.in_stock')} />;
}

function ExpiryLabel({
  balance,
  language,
  t,
}: {
  balance: InventoryBalance;
  language: string;
  t: ReturnType<typeof useTranslation<'inventory'>>['t'];
}) {
  if (!balance.nearest_expiry_date || balance.days_until_expiry === null) {
    return <Typography color="text.secondary">—</Typography>;
  }
  const expired = balance.days_until_expiry < 0;
  const soon = balance.days_until_expiry <= 30;
  return (
    <Stack spacing={0.25}>
      <Typography variant="body2">
        {new Intl.DateTimeFormat(language, { dateStyle: 'medium' }).format(
          new Date(`${balance.nearest_expiry_date}T00:00:00`),
        )}
      </Typography>
      <Typography
        variant="caption"
        color={expired ? 'error.main' : soon ? 'warning.main' : 'text.secondary'}
      >
        {expired
          ? t('expiredDaysAgo', { count: Math.abs(balance.days_until_expiry) })
          : t('daysRemaining', { count: balance.days_until_expiry })}
      </Typography>
    </Stack>
  );
}

function AdjustmentDialog({
  organizationId,
  balance,
  onClose,
  inventoryRootKey,
}: {
  organizationId: string;
  balance: InventoryBalance;
  onClose: () => void;
  inventoryRootKey: readonly string[];
}) {
  const { t, i18n } = useTranslation('inventory');
  const queryClient = useQueryClient();
  const [newOnHand, setNewOnHand] = useState(balance.on_hand);
  const [reason, setReason] = useState('');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const productName = isArabic ? balance.product_name_ar : balance.product_name_en;
  const mutation = useMutation({
    mutationFn: () =>
      inventoryApi.adjustBalance(organizationId, balance.id, {
        new_on_hand: newOnHand,
        reason: reason.trim(),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: inventoryRootKey });
      toast.success(t('adjustSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('saveError')),
  });
  const validQuantity = Number.isFinite(Number(newOnHand)) && Number(newOnHand) >= 0;

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('adjustTitle')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity="info">
            {t('adjustDescription', { product: productName, reserved: balance.reserved })}
          </Alert>
          <TextField
            autoFocus
            type="number"
            label={t('newOnHand')}
            value={newOnHand}
            onChange={(event) => setNewOnHand(event.target.value)}
            error={!validQuantity}
            slotProps={{ htmlInput: { min: 0, step: 0.001 } }}
          />
          <TextField
            label={t('adjustReason')}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            multiline
            minRows={3}
            required
            helperText={t('reasonHint')}
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('cancel')}
        </Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={!validQuantity || !reason.trim() || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'saveAdjustment')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SettingsDialog({
  organizationId,
  balance,
  onClose,
  inventoryRootKey,
}: {
  organizationId: string;
  balance: InventoryBalance;
  onClose: () => void;
  inventoryRootKey: readonly string[];
}) {
  const { t } = useTranslation('inventory');
  const queryClient = useQueryClient();
  const [threshold, setThreshold] = useState(balance.low_stock_threshold);
  const [expiryDate, setExpiryDate] = useState(balance.nearest_expiry_date ?? '');
  const mutation = useMutation({
    mutationFn: () =>
      inventoryApi.updateBalanceSettings(organizationId, balance.id, {
        low_stock_threshold: threshold,
        nearest_expiry_date: expiryDate || null,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: inventoryRootKey });
      toast.success(t('settingsSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('saveError')),
  });
  const validThreshold = Number.isFinite(Number(threshold)) && Number(threshold) >= 0;

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('settingsTitle')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <TextField
            autoFocus
            type="number"
            label={t('lowStockThreshold')}
            value={threshold}
            onChange={(event) => setThreshold(event.target.value)}
            error={!validThreshold}
            helperText={t('thresholdHint')}
            slotProps={{ htmlInput: { min: 0, step: 0.001 } }}
          />
          <DatePickerInput
            name="inventory-nearest-expiry-date"
            label={t('nearestExpiryDate')}
            value={expiryDate}
            onChange={setExpiryDate}
            helperText={t('expiryHint')}
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('cancel')}
        </Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={!validThreshold || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function HistoryDialog({
  organizationId,
  balance,
  onClose,
}: {
  organizationId: string;
  balance: InventoryBalance;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation('inventory');
  const [page, setPage] = useState(1);
  const language = i18n.resolvedLanguage === 'en' ? 'en-US' : 'ar-SY';
  const query = useQuery({
    queryKey: ['inventory', organizationId, 'movements', balance.id, page],
    queryFn: () =>
      inventoryApi.getMovements(organizationId, {
        balance_id: balance.id,
        page,
        page_size: 10,
      }),
  });
  const movements = query.data?.results ?? [];
  const pageCount = Math.max(1, Math.ceil((query.data?.count ?? 0) / 10));

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>{t('historyTitle')}</DialogTitle>
      <DialogContent>
        <Stack spacing={1.5} sx={{ pt: 1 }}>
          {query.isLoading ? <Skeleton count={4} height={70} borderRadius={12} /> : null}
          {query.isError ? <Alert severity="error">{t('historyLoadError')}</Alert> : null}
          {query.isSuccess && movements.length === 0 ? (
            <Alert severity="info">{t('noMovements')}</Alert>
          ) : null}
          {movements.map((movement) => (
            <Card key={movement.id} variant="outlined">
              <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
                <Stack
                  direction={{ xs: 'column', sm: 'row' }}
                  spacing={1}
                  sx={{ justifyContent: 'space-between' }}
                >
                  <Box>
                    <Typography variant="subtitle2">
                      {t(`movement.${movement.movement_type}`)}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {movement.reason}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {movement.actor_name || t('systemActor')} ·{' '}
                      {new Intl.DateTimeFormat(language, {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      }).format(new Date(movement.created_at))}
                    </Typography>
                  </Box>
                  <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
                    <Box sx={{ textAlign: 'center' }}>
                      <Typography variant="caption" color="text.secondary">
                        {t('onHandDelta')}
                      </Typography>
                      <Typography
                        variant="subtitle2"
                        color={Number(movement.on_hand_delta) < 0 ? 'error.main' : 'success.main'}
                      >
                        {formatSignedQuantity(movement.on_hand_delta, language)}
                      </Typography>
                    </Box>
                    <Box sx={{ textAlign: 'center' }}>
                      <Typography variant="caption" color="text.secondary">
                        {t('balanceAfter')}
                      </Typography>
                      <Typography variant="subtitle2">
                        {formatQuantity(movement.on_hand_after, language)}
                      </Typography>
                    </Box>
                  </Stack>
                </Stack>
              </CardContent>
            </Card>
          ))}
          {(query.data?.count ?? 0) > 10 ? (
            <Pagination
              page={page}
              count={pageCount}
              color="primary"
              onChange={(_event, nextPage) => setPage(nextPage)}
              sx={{ alignSelf: 'center', pt: 1 }}
            />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('close')}</Button>
      </DialogActions>
    </Dialog>
  );
}

function InventoryTableSkeleton() {
  return (
    <Stack spacing={1} aria-hidden>
      <Skeleton height={48} borderRadius={10} />
      {[1, 2, 3, 4, 5].map((item) => (
        <Skeleton key={item} height={68} borderRadius={10} />
      ))}
    </Stack>
  );
}

function formatQuantity(value: string, language: string): string {
  return new Intl.NumberFormat(language, { maximumFractionDigits: 3 }).format(Number(value));
}

function formatSignedQuantity(value: string, language: string): string {
  const quantity = Number(value);
  const formatted = formatQuantity(value, language);
  return quantity > 0 ? `+${formatted}` : formatted;
}
