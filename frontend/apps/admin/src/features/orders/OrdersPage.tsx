import CancelOutlinedIcon from '@mui/icons-material/CancelOutlined';
import CheckCircleOutlineRoundedIcon from '@mui/icons-material/CheckCircleOutlineRounded';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import InventoryOutlinedIcon from '@mui/icons-material/InventoryOutlined';
import LocalMallOutlinedIcon from '@mui/icons-material/LocalMallOutlined';
import PlaylistAddCheckOutlinedIcon from '@mui/icons-material/PlaylistAddCheckOutlined';
import AssignmentReturnOutlinedIcon from '@mui/icons-material/AssignmentReturnOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import SettingsOutlinedIcon from '@mui/icons-material/SettingsOutlined';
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
  DialogTitle,
  Divider,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Pagination,
  Stack,
  Tab,
  Tabs,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  normalizeApiError,
  ordersApi,
  type CustomerOrder,
  type OrderStatus,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import CustomersPanel from '@/features/orders/CustomersPanel';
import OrderSettingsPanel from '@/features/orders/OrderSettingsPanel';
import OrderPickingDialog from '@/features/orders/OrderPickingDialog';
import OrderReturnDialog from '@/features/orders/OrderReturnDialog';
import { formatSyp } from '@/features/orders/orderUtils';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;
const orderStatuses: Array<OrderStatus | 'all'> = [
  'all',
  'new',
  'accepted',
  'picking',
  'ready',
  'out_for_delivery',
  'delivered',
  'rejected',
  'cancelled',
  'delivery_failed',
  'partially_returned',
  'returned',
];

type PageTab = 'orders' | 'customers' | 'settings';
type OrderAction = 'accept' | 'reject' | 'cancel';

export default function OrdersPage() {
  const { t, i18n } = useTranslation('orders');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canViewCustomers = hasPermission(membership, 'customers.view');
  const canManageSettings =
    hasPermission(membership, 'orders.edit') || hasPermission(membership, 'products.change_price');
  const canAccept = hasPermission(membership, 'orders.accept');
  const canReject = hasPermission(membership, 'orders.reject');
  const canCancel = hasPermission(membership, 'orders.cancel');
  const canPrepare = hasPermission(membership, 'orders.prepare');
  const canRefund = hasPermission(membership, 'orders.refund');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  const [tab, setTab] = useState<PageTab>('orders');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [statusFilter, setStatusFilter] = useState<OrderStatus | 'all'>('all');
  const [detailsTarget, setDetailsTarget] = useState<CustomerOrder | null>(null);
  const [actionTarget, setActionTarget] = useState<{
    order: CustomerOrder;
    action: OrderAction;
  } | null>(null);
  const [pickingTarget, setPickingTarget] = useState<CustomerOrder | null>(null);
  const [returnTarget, setReturnTarget] = useState<CustomerOrder | null>(null);
  const queryClient = useQueryClient();

  const rootKey = ['orders', organizationId] as const;
  const startPickingMutation = useMutation({
    mutationFn: (order: CustomerOrder) => ordersApi.startPicking(organizationId, order.id),
    onSuccess: async (order) => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      setPickingTarget(order);
      toast.success(t('picking.started'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('actionError')),
  });
  const query = useQuery({
    queryKey: [...rootKey, 'list', page, deferredSearch, statusFilter],
    queryFn: () =>
      ordersApi.getOrders(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(statusFilter !== 'all' ? { status: statusFilter } : {}),
      }),
    enabled: Boolean(organizationId) && tab === 'orders',
    placeholderData: keepPreviousData,
  });
  const summaryQuery = useQuery({
    queryKey: [...rootKey, 'summary'],
    queryFn: () => ordersApi.getSummary(organizationId),
    enabled: Boolean(organizationId),
  });
  const orders = query.data?.results ?? [];
  const total = query.data?.count ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{ alignItems: { md: 'flex-start' }, justifyContent: 'space-between' }}
      >
        <Stack direction="row" spacing={1.5}>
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
            <LocalMallOutlinedIcon />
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
        <Chip
          color={summaryQuery.data?.new ? 'warning' : 'success'}
          label={t('newOrdersCount', { count: summaryQuery.data?.new ?? 0 })}
          sx={{ fontWeight: 700 }}
        />
      </Stack>

      <Grid container spacing={2}>
        <SummaryCard
          label={t('summary.new')}
          value={summaryQuery.data?.new}
          icon={<LocalMallOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('summary.accepted')}
          value={summaryQuery.data?.accepted}
          icon={<CheckCircleOutlineRoundedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('summary.reservedLines')}
          value={summaryQuery.data?.reserved_lines}
          icon={<InventoryOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('summary.todayTotal')}
          value={
            summaryQuery.data
              ? formatSyp(summaryQuery.data.today_total_syp, language, t('syp'))
              : undefined
          }
          icon={<LocalMallOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
      </Grid>

      <Card>
        <Tabs
          value={tab}
          onChange={(_event, value: PageTab) => setTab(value)}
          variant="scrollable"
          scrollButtons="auto"
          sx={{ px: 2, borderBottom: '1px solid', borderColor: 'divider' }}
        >
          <Tab
            value="orders"
            icon={<LocalMallOutlinedIcon />}
            iconPosition="start"
            label={t('tabs.orders')}
          />
          {canViewCustomers ? (
            <Tab
              value="customers"
              icon={<GroupsOutlinedIcon />}
              iconPosition="start"
              label={t('tabs.customers')}
            />
          ) : null}
          {canManageSettings ? (
            <Tab
              value="settings"
              icon={<SettingsOutlinedIcon />}
              iconPosition="start"
              label={t('tabs.settings')}
            />
          ) : null}
        </Tabs>

        {tab === 'orders' ? (
          <CardContent sx={{ position: 'relative' }}>
            {query.isFetching && !query.isLoading ? (
              <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
            ) : null}
            <Stack spacing={2.25}>
              <Grid container spacing={1.5}>
                <Grid size={{ xs: 12, md: 8 }}>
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
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 4 }}>
                  <TextField
                    select
                    label={t('statusFilter')}
                    value={statusFilter}
                    onChange={(event) => {
                      setStatusFilter(event.target.value as OrderStatus | 'all');
                      setPage(1);
                    }}
                  >
                    {orderStatuses.map((value) => (
                      <MenuItem key={value} value={value}>
                        {t(`status.${value}`)}
                      </MenuItem>
                    ))}
                  </TextField>
                </Grid>
              </Grid>

              {query.isLoading ? <OrderListSkeleton /> : null}
              {query.isError ? (
                <Alert
                  severity="error"
                  action={<Button onClick={() => void query.refetch()}>{t('retry')}</Button>}
                >
                  {t('loadError')}
                </Alert>
              ) : null}
              {query.isSuccess && total === 0 ? (
                <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                  <LocalMallOutlinedIcon color="primary" sx={{ fontSize: 54 }} />
                  <Typography variant="h5">{t('emptyTitle')}</Typography>
                  <Typography color="text.secondary">{t('emptyDescription')}</Typography>
                </Stack>
              ) : null}

              <Stack spacing={1.25}>
                {orders.map((order) => (
                  <OrderCard
                    key={order.id}
                    order={order}
                    language={language}
                    canAccept={canAccept}
                    canReject={canReject}
                    canCancel={canCancel}
                    canPrepare={canPrepare}
                    canRefund={canRefund}
                    onDetails={() => setDetailsTarget(order)}
                    onAction={(action) => setActionTarget({ order, action })}
                    onPicking={() => {
                      if (order.status === 'accepted') startPickingMutation.mutate(order);
                      else setPickingTarget(order);
                    }}
                    onReturn={() => setReturnTarget(order)}
                  />
                ))}
              </Stack>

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
        ) : null}
        {tab === 'customers' && canViewCustomers ? (
          <CustomersPanel organizationId={organizationId} />
        ) : null}
        {tab === 'settings' && canManageSettings ? (
          <OrderSettingsPanel organizationId={organizationId} membership={membership} />
        ) : null}
      </Card>

      {detailsTarget ? (
        <OrderDetailsDialog
          order={detailsTarget}
          language={language}
          onClose={() => setDetailsTarget(null)}
        />
      ) : null}
      {actionTarget ? (
        <OrderActionDialog
          organizationId={organizationId}
          target={actionTarget}
          rootKey={rootKey}
          onClose={() => setActionTarget(null)}
        />
      ) : null}
      {pickingTarget ? (
        <OrderPickingDialog
          organizationId={organizationId}
          order={pickingTarget}
          language={isArabic ? 'ar' : 'en'}
          onClose={() => setPickingTarget(null)}
          onUpdated={(updated) => {
            setPickingTarget(updated);
            void queryClient.invalidateQueries({ queryKey: rootKey });
          }}
        />
      ) : null}
      {returnTarget ? (
        <OrderReturnDialog
          organizationId={organizationId}
          order={returnTarget}
          language={language}
          rootKey={rootKey}
          onClose={() => setReturnTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function SummaryCard({
  label,
  value,
  icon,
  loading,
}: {
  label: string;
  value: number | string | undefined;
  icon: React.ReactNode;
  loading: boolean;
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
                bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                color: 'primary.main',
              }}
            >
              {icon}
            </Box>
            <Box>
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              {loading ? (
                <Skeleton width={70} height={32} />
              ) : (
                <Typography variant="h4">{value ?? 0}</Typography>
              )}
            </Box>
          </Stack>
        </CardContent>
      </Card>
    </Grid>
  );
}

function OrderCard({
  order,
  language,
  canAccept,
  canReject,
  canCancel,
  canPrepare,
  canRefund,
  onDetails,
  onAction,
  onPicking,
  onReturn,
}: {
  order: CustomerOrder;
  language: string;
  canAccept: boolean;
  canReject: boolean;
  canCancel: boolean;
  canPrepare: boolean;
  canRefund: boolean;
  onDetails: () => void;
  onAction: (action: OrderAction) => void;
  onPicking: () => void;
  onReturn: () => void;
}) {
  const { t } = useTranslation('orders');
  const canCancelCurrent = ['new', 'accepted', 'picking'].includes(order.status) && canCancel;
  return (
    <Card
      variant="outlined"
      data-testid="admin-order-card"
      data-order-number={order.order_number}
      sx={{
        '&:hover': { borderColor: 'primary.main', boxShadow: 1 },
        borderInlineStart: '4px solid',
        borderInlineStartColor: order.status === 'new' ? 'warning.main' : 'primary.main',
      }}
    >
      <CardContent>
        <Grid container spacing={2} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 3 }}>
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
              <Typography variant="h6">{order.order_number}</Typography>
              <OrderStatusChip status={order.status} />
            </Stack>
            <Typography variant="body2" color="text.secondary">
              {order.customer_name} · {order.customer_phone}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {new Intl.DateTimeFormat(language, {
                dateStyle: 'medium',
                timeStyle: 'short',
              }).format(new Date(order.created_at))}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('items')}
            </Typography>
            <Typography variant="subtitle1">{order.lines.length}</Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('zone')}
            </Typography>
            <Typography variant="subtitle2" noWrap>
              {language.startsWith('ar')
                ? order.delivery_zone_name_ar
                : order.delivery_zone_name_en}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('total')}
            </Typography>
            <Typography variant="subtitle1">
              {formatSyp(order.final_total_syp ?? order.total_syp, language, t('syp'))}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 3 }}>
            <Stack direction="row" spacing={0.5} sx={{ justifyContent: 'flex-end' }}>
              <Tooltip title={t('viewDetails')}>
                <IconButton size="small" onClick={onDetails}>
                  <VisibilityOutlinedIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              {order.status === 'new' && canAccept ? (
                <Tooltip title={t('accept')}>
                  <IconButton size="small" color="success" onClick={() => onAction('accept')}>
                    <CheckCircleOutlineRoundedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {order.status === 'new' && canReject ? (
                <Tooltip title={t('reject')}>
                  <IconButton size="small" color="error" onClick={() => onAction('reject')}>
                    <CancelOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {canPrepare && ['accepted', 'picking', 'ready'].includes(order.status) ? (
                <Tooltip title={t(order.status === 'accepted' ? 'picking.start' : 'picking.open')}>
                  <IconButton size="small" color="primary" onClick={onPicking}>
                    <PlaylistAddCheckOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {canCancelCurrent ? (
                <Tooltip title={t('cancel')}>
                  <IconButton size="small" onClick={() => onAction('cancel')}>
                    <CancelOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {canRefund && ['delivered', 'partially_returned'].includes(order.status) ? (
                <Tooltip title={t('returns.open')}>
                  <IconButton size="small" color="warning" onClick={onReturn}>
                    <AssignmentReturnOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
            </Stack>
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  );
}

function OrderStatusChip({ status }: { status: OrderStatus }) {
  const { t } = useTranslation('orders');
  const color = getStatusColor(status);
  return <Chip size="small" color={color} label={t(`status.${status}`)} />;
}

function getStatusColor(status: OrderStatus): 'default' | 'info' | 'warning' | 'success' | 'error' {
  if (status === 'new') return 'warning';
  if (['accepted', 'picking', 'ready', 'out_for_delivery'].includes(status)) return 'info';
  if (status === 'delivered') return 'success';
  if (['rejected', 'cancelled', 'delivery_failed', 'returned'].includes(status)) return 'error';
  return 'default';
}

function OrderDetailsDialog({
  order,
  language,
  onClose,
}: {
  order: CustomerOrder;
  language: string;
  onClose: () => void;
}) {
  const { t } = useTranslation('orders');
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="lg">
      <DialogTitle>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
          <Typography variant="h5">{order.order_number}</Typography>
          <OrderStatusChip status={order.status} />
        </Stack>
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ pt: 1 }}>
          <Grid container spacing={2}>
            <InfoItem
              label={t('customer')}
              value={`${order.customer_name} · ${order.customer_phone}`}
            />
            <InfoItem label={t('address')} value={order.address_description} />
            <InfoItem
              label={t('zone')}
              value={
                language.startsWith('ar')
                  ? order.delivery_zone_name_ar
                  : order.delivery_zone_name_en
              }
            />
            <InfoItem label={t('paymentMethod')} value={t(`payment.${order.payment_method}`)} />
            <InfoItem
              label={t('exchangeRate')}
              value={`1 USD = ${order.exchange_rate_usd_to_syp} ${t('syp')}`}
            />
            <InfoItem label={t('notes')} value={order.notes || '—'} />
          </Grid>

          <Box sx={{ overflowX: 'auto' }}>
            <Table sx={{ minWidth: 820 }}>
              <TableHead>
                <TableRow>
                  <TableCell>{t('product')}</TableCell>
                  <TableCell>{t('quantity')}</TableCell>
                  <TableCell>{t('reserved')}</TableCell>
                  <TableCell>{t('unitPrice')}</TableCell>
                  <TableCell>{t('lineTotal')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {order.lines.map((line) => (
                  <TableRow key={line.id}>
                    <TableCell>
                      <Typography variant="subtitle2">
                        {language.startsWith('ar') ? line.product_name_ar : line.product_name_en}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {language.startsWith('ar') ? line.variant_name_ar : line.variant_name_en} ·{' '}
                        {line.sku || line.barcode || '—'}
                      </Typography>
                    </TableCell>
                    <TableCell>{line.fulfilled_quantity ?? line.requested_quantity}</TableCell>
                    <TableCell>{line.reserved_quantity}</TableCell>
                    <TableCell>{formatSyp(line.unit_price_syp, language, t('syp'))}</TableCell>
                    <TableCell>{formatSyp(line.line_total_syp, language, t('syp'))}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>

          <Divider />
          {order.returns.length > 0 ? (
            <Box>
              <Typography variant="h6" sx={{ mb: 1 }}>
                {t('returns.history')}
              </Typography>
              <Stack spacing={1}>
                {order.returns.map((returnRecord) => (
                  <Card key={returnRecord.id} variant="outlined">
                    <CardContent>
                      <Stack
                        direction={{ xs: 'column', sm: 'row' }}
                        spacing={1}
                        sx={{ justifyContent: 'space-between' }}
                      >
                        <Box>
                          <Typography variant="subtitle1">{returnRecord.return_number}</Typography>
                          <Typography variant="body2" color="text.secondary">
                            {returnRecord.reason} · {returnRecord.processed_by_code}
                          </Typography>
                        </Box>
                        <Typography variant="subtitle1" color="warning.main">
                          {formatSyp(returnRecord.total_refund_syp, language, t('syp'))}
                        </Typography>
                      </Stack>
                      <Stack spacing={0.5} sx={{ mt: 1 }}>
                        {returnRecord.lines.map((line) => (
                          <Typography key={line.id} variant="body2" color="text.secondary">
                            {language.startsWith('ar')
                              ? line.product_name_ar
                              : line.product_name_en}{' '}
                            · {line.quantity} · {t(`returns.${line.condition}`)}
                          </Typography>
                        ))}
                      </Stack>
                    </CardContent>
                  </Card>
                ))}
              </Stack>
            </Box>
          ) : null}

          {order.returns.length > 0 ? <Divider /> : null}
          <Stack spacing={0.75} sx={{ alignSelf: 'flex-end', minWidth: 280 }}>
            <AmountRow
              label={t('subtotal')}
              value={formatSyp(
                order.final_subtotal_syp ?? order.prepared_subtotal_syp,
                language,
                t('syp'),
              )}
            />
            <AmountRow
              label={t('discount')}
              value={formatSyp(
                order.final_discount_syp ?? order.prepared_discount_syp,
                language,
                t('syp'),
              )}
            />
            {order.discounts.map((item) => (
              <AmountRow
                key={item.id}
                label={`${language.startsWith('ar') ? item.source_name_ar : item.source_name_en}${item.code ? ` (${item.code})` : ''}`}
                value={`-${formatSyp(item.final_amount_syp ?? item.amount_syp, language, t('syp'))}`}
              />
            ))}
            <AmountRow
              label={t('deliveryFee')}
              value={formatSyp(
                order.final_delivery_fee_syp ?? order.prepared_delivery_fee_syp,
                language,
                t('syp'),
              )}
            />
            <AmountRow
              label={t('total')}
              value={formatSyp(
                order.final_total_syp ?? order.prepared_total_syp,
                language,
                t('syp'),
              )}
              strong
            />
          </Stack>

          <Box>
            <Typography variant="h6" sx={{ mb: 1 }}>
              {t('statusHistory')}
            </Typography>
            <Stack spacing={1}>
              {order.status_events.map((event) => (
                <Stack key={event.id} direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
                  <Box sx={{ width: 9, height: 9, borderRadius: '50%', bgcolor: 'primary.main' }} />
                  <OrderStatusChip status={event.to_status} />
                  <Typography variant="body2" color="text.secondary">
                    {new Intl.DateTimeFormat(language, {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    }).format(new Date(event.created_at))}
                    {event.actor_code ? ` · ${event.actor_code}` : ''}
                    {event.reason ? ` · ${event.reason}` : ''}
                  </Typography>
                </Stack>
              ))}
            </Stack>
          </Box>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('close')}</Button>
      </DialogActions>
    </Dialog>
  );
}

function InfoItem({ label, value }: { label: string; value: string }) {
  return (
    <Grid size={{ xs: 12, sm: 6, lg: 4 }}>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography>{value}</Typography>
    </Grid>
  );
}

function AmountRow({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: string;
  strong?: boolean;
}) {
  return (
    <Stack direction="row" sx={{ justifyContent: 'space-between', gap: 3 }}>
      <Typography color={strong ? 'text.primary' : 'text.secondary'}>{label}</Typography>
      <Typography sx={{ fontWeight: strong ? 800 : 600 }}>{value}</Typography>
    </Stack>
  );
}

function OrderActionDialog({
  organizationId,
  target,
  rootKey,
  onClose,
}: {
  organizationId: string;
  target: { order: CustomerOrder; action: OrderAction };
  rootKey: readonly string[];
  onClose: () => void;
}) {
  const { t } = useTranslation('orders');
  const queryClient = useQueryClient();
  const [reason, setReason] = useState('');
  const needsReason = target.action !== 'accept';
  const mutation = useMutation({
    mutationFn: () => {
      if (target.action === 'accept') {
        return ordersApi.acceptOrder(organizationId, target.order.id);
      }
      if (target.action === 'reject') {
        return ordersApi.rejectOrder(organizationId, target.order.id, reason.trim());
      }
      return ordersApi.cancelOrder(organizationId, target.order.id, reason.trim());
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(t(`actionSuccess.${target.action}`));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('actionError')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t(`actionTitle.${target.action}`)}</DialogTitle>
      <DialogContent>
        <Alert severity={target.action === 'accept' ? 'info' : 'warning'} sx={{ mt: 1, mb: 2 }}>
          {t(`actionMessage.${target.action}`, { number: target.order.order_number })}
        </Alert>
        {needsReason ? (
          <TextField
            autoFocus
            label={t('reason')}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            multiline
            minRows={3}
            required
          />
        ) : null}
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          color={target.action === 'accept' ? 'success' : 'error'}
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || (needsReason && !reason.trim())}
        >
          {t(mutation.isPending ? 'saving' : `confirm.${target.action}`)}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function OrderListSkeleton() {
  return (
    <Stack spacing={1.25} aria-label="loading">
      {[0, 1, 2].map((item) => (
        <Card key={item} variant="outlined">
          <CardContent>
            <Grid container spacing={2}>
              <Grid size={{ xs: 12, md: 4 }}>
                <Skeleton width="70%" height={28} />
                <Skeleton width="50%" />
              </Grid>
              <Grid size={{ xs: 6, md: 2 }}>
                <Skeleton width="55%" />
              </Grid>
              <Grid size={{ xs: 6, md: 2 }}>
                <Skeleton width="65%" />
              </Grid>
              <Grid size={{ xs: 6, md: 2 }}>
                <Skeleton width="65%" />
              </Grid>
              <Grid size={{ xs: 6, md: 2 }}>
                <Skeleton width="45%" />
              </Grid>
            </Grid>
          </CardContent>
        </Card>
      ))}
    </Stack>
  );
}
