import AssignmentIndOutlinedIcon from '@mui/icons-material/AssignmentIndOutlined';
import CheckCircleOutlineRoundedIcon from '@mui/icons-material/CheckCircleOutlineRounded';
import LocalShippingOutlinedIcon from '@mui/icons-material/LocalShippingOutlined';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import PhoneOutlinedIcon from '@mui/icons-material/PhoneOutlined';
import ReplayOutlinedIcon from '@mui/icons-material/ReplayOutlined';
import RouteOutlinedIcon from '@mui/icons-material/RouteOutlined';
import WhatsAppIcon from '@mui/icons-material/WhatsApp';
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
  InputAdornment,
  MenuItem,
  Pagination,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  deliveryApi,
  normalizeApiError,
  type DeliveryAssignment,
  type DeliveryDriver,
  type DeliveryOrder,
  type DeliveryStatus,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import { formatSyp } from '@/features/orders/orderUtils';
import { LocationMapDialog } from '@/components/maps/LocationMapDialog';
import { googleMapsDirectionsUrl, parseMapPoint } from '@/components/maps/mapUtils';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 12;
type DeliveryTab = 'dispatch' | 'mine';

export default function DeliveryPage() {
  const { t, i18n } = useTranslation('delivery');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'orders.assign_delivery');
  const canViewMine = hasPermission(membership, 'delivery.view_assigned');
  const canUpdate = hasPermission(membership, 'delivery.update_status');
  const canCollect = hasPermission(membership, 'delivery.collect');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  const [requestedTab, setTab] = useState<DeliveryTab>('dispatch');
  const tab: DeliveryTab =
    canManage && (requestedTab === 'dispatch' || !canViewMine) ? 'dispatch' : 'mine';
  const [dispatchPage, setDispatchPage] = useState(1);
  const [readyPage, setReadyPage] = useState(1);
  const [myPage, setMyPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [statusFilter, setStatusFilter] = useState<DeliveryStatus | 'all'>('all');
  const [assignTarget, setAssignTarget] = useState<DeliveryOrder | null>(null);
  const [completeTarget, setCompleteTarget] = useState<DeliveryAssignment | null>(null);
  const [failTarget, setFailTarget] = useState<DeliveryAssignment | null>(null);
  const [mapTarget, setMapTarget] = useState<DeliveryAssignment | null>(null);
  const mapPoint = mapTarget
    ? parseMapPoint(mapTarget.order.address_latitude, mapTarget.order.address_longitude)
    : null;
  const queryClient = useQueryClient();
  const rootKey = ['delivery', organizationId] as const;

  const summaryQuery = useQuery({
    queryKey: [...rootKey, 'summary'],
    queryFn: () => deliveryApi.getSummary(organizationId),
    enabled: Boolean(organizationId) && canManage,
  });
  const readyQuery = useQuery({
    queryKey: [...rootKey, 'ready', readyPage],
    queryFn: () =>
      deliveryApi.getReadyOrders(organizationId, { page: readyPage, page_size: PAGE_SIZE }),
    enabled: Boolean(organizationId) && canManage && tab === 'dispatch',
    placeholderData: keepPreviousData,
  });
  const assignmentsQuery = useQuery({
    queryKey: [...rootKey, 'assignments', dispatchPage, deferredSearch, statusFilter],
    queryFn: () =>
      deliveryApi.getAssignments(organizationId, {
        page: dispatchPage,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(statusFilter === 'all' ? {} : { status: statusFilter }),
      }),
    enabled: Boolean(organizationId) && canManage && tab === 'dispatch',
    placeholderData: keepPreviousData,
  });
  const driversQuery = useQuery({
    queryKey: [...rootKey, 'drivers'],
    queryFn: () => deliveryApi.getDrivers(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId) && canManage,
  });
  const myAssignmentsQuery = useQuery({
    queryKey: [...rootKey, 'mine', myPage, statusFilter],
    queryFn: () =>
      deliveryApi.getMyAssignments(organizationId, {
        page: myPage,
        page_size: PAGE_SIZE,
        ...(statusFilter === 'all' ? {} : { status: statusFilter }),
      }),
    enabled: Boolean(organizationId) && canViewMine && tab === 'mine',
    placeholderData: keepPreviousData,
  });
  const refresh = async () => queryClient.invalidateQueries({ queryKey: rootKey });
  const startMutation = useMutation({
    mutationFn: (assignment: DeliveryAssignment) =>
      deliveryApi.startDelivery(organizationId, assignment.id),
    onSuccess: async () => {
      await refresh();
      toast.success(t('messages.started'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.error')),
  });

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{ justifyContent: 'space-between' }}
      >
        <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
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
            <LocalShippingOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary">{t('subtitle')}</Typography>
          </Box>
        </Stack>
        {canViewMine ? (
          <Chip
            color="primary"
            variant={tab === 'mine' ? 'filled' : 'outlined'}
            icon={<RouteOutlinedIcon />}
            label={t('tabs.mine')}
            onClick={() => setTab('mine')}
          />
        ) : null}
      </Stack>

      {canManage ? (
        <Grid container spacing={2}>
          <SummaryCard
            label={t('summary.ready')}
            value={summaryQuery.data?.ready_unassigned}
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label={t('summary.assigned')}
            value={summaryQuery.data?.assigned}
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label={t('summary.out')}
            value={summaryQuery.data?.out_for_delivery}
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label={t('summary.collected')}
            value={
              summaryQuery.data
                ? formatSyp(summaryQuery.data.collected_today_syp, language, t('syp'))
                : undefined
            }
            loading={summaryQuery.isLoading}
          />
        </Grid>
      ) : null}

      <Card>
        <Tabs
          value={tab}
          onChange={(_event, value: DeliveryTab) => setTab(value)}
          sx={{ px: 2, borderBottom: '1px solid', borderColor: 'divider' }}
        >
          {canManage ? <Tab value="dispatch" label={t('tabs.dispatch')} /> : null}
          {canViewMine ? <Tab value="mine" label={t('tabs.mine')} /> : null}
        </Tabs>
        <CardContent>
          {tab === 'dispatch' && canManage ? (
            <Stack spacing={3}>
              <SectionTitle
                title={t('readyOrders.title')}
                description={t('readyOrders.description')}
              />
              {readyQuery.isLoading ? <DeliverySkeleton /> : null}
              {readyQuery.isError ? <Alert severity="error">{t('loadError')}</Alert> : null}
              {readyQuery.data?.results.length === 0 ? (
                <EmptyState text={t('readyOrders.empty')} />
              ) : null}
              <Grid container spacing={1.5}>
                {readyQuery.data?.results.map((order) => (
                  <Grid key={order.id} size={{ xs: 12, lg: 6 }}>
                    <ReadyOrderCard
                      order={order}
                      language={language}
                      onAssign={() => setAssignTarget(order)}
                    />
                  </Grid>
                ))}
              </Grid>
              <PageControl
                count={readyQuery.data?.count}
                page={readyPage}
                onChange={setReadyPage}
              />

              <SectionTitle
                title={t('assignments.title')}
                description={t('assignments.description')}
              />
              <Grid container spacing={1.5}>
                <Grid size={{ xs: 12, md: 8 }}>
                  <TextField
                    value={search}
                    onChange={(event) => {
                      setSearch(event.target.value);
                      setDispatchPage(1);
                    }}
                    placeholder={t('assignments.search')}
                    slotProps={{
                      input: {
                        startAdornment: (
                          <InputAdornment position="start">
                            <AssignmentIndOutlinedIcon fontSize="small" />
                          </InputAdornment>
                        ),
                      },
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 4 }}>
                  <StatusSelect
                    value={statusFilter}
                    onChange={(value) => {
                      setStatusFilter(value);
                      setDispatchPage(1);
                    }}
                  />
                </Grid>
              </Grid>
              {assignmentsQuery.isLoading ? <DeliverySkeleton /> : null}
              {assignmentsQuery.isError ? <Alert severity="error">{t('loadError')}</Alert> : null}
              <Stack spacing={1.25}>
                {assignmentsQuery.data?.results.map((assignment) => (
                  <AssignmentCard
                    key={assignment.id}
                    assignment={assignment}
                    language={language}
                    canReassign={assignment.status === 'failed'}
                    onReassign={() => setAssignTarget(assignment.order)}
                  />
                ))}
              </Stack>
              <PageControl
                count={assignmentsQuery.data?.count}
                page={dispatchPage}
                onChange={setDispatchPage}
              />
            </Stack>
          ) : null}

          {tab === 'mine' && canViewMine ? (
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1.5}
                sx={{ justifyContent: 'space-between' }}
              >
                <SectionTitle title={t('mine.title')} description={t('mine.description')} />
                <Box sx={{ minWidth: { sm: 240 } }}>
                  <StatusSelect
                    value={statusFilter}
                    onChange={(value) => {
                      setStatusFilter(value);
                      setMyPage(1);
                    }}
                  />
                </Box>
              </Stack>
              {myAssignmentsQuery.isLoading ? <DeliverySkeleton /> : null}
              {myAssignmentsQuery.isError ? <Alert severity="error">{t('loadError')}</Alert> : null}
              {myAssignmentsQuery.data?.results.length === 0 ? (
                <EmptyState text={t('mine.empty')} />
              ) : null}
              <Grid container spacing={2}>
                {myAssignmentsQuery.data?.results.map((assignment) => (
                  <Grid key={assignment.id} size={{ xs: 12, xl: 6 }}>
                    <MyDeliveryCard
                      assignment={assignment}
                      language={language}
                      canUpdate={canUpdate}
                      canCollect={canCollect}
                      starting={startMutation.isPending}
                      onStart={() => startMutation.mutate(assignment)}
                      onComplete={() => setCompleteTarget(assignment)}
                      onFail={() => setFailTarget(assignment)}
                      onShowMap={() => setMapTarget(assignment)}
                    />
                  </Grid>
                ))}
              </Grid>
              <PageControl
                count={myAssignmentsQuery.data?.count}
                page={myPage}
                onChange={setMyPage}
              />
            </Stack>
          ) : null}
        </CardContent>
      </Card>

      {assignTarget ? (
        <AssignDialog
          organizationId={organizationId}
          order={assignTarget}
          drivers={driversQuery.data?.results ?? []}
          onClose={() => setAssignTarget(null)}
          onSuccess={async () => {
            setAssignTarget(null);
            await refresh();
          }}
        />
      ) : null}
      {completeTarget ? (
        <CompleteDialog
          organizationId={organizationId}
          assignment={completeTarget}
          onClose={() => setCompleteTarget(null)}
          onSuccess={async () => {
            setCompleteTarget(null);
            await refresh();
          }}
        />
      ) : null}
      {failTarget ? (
        <FailDialog
          organizationId={organizationId}
          assignment={failTarget}
          onClose={() => setFailTarget(null)}
          onSuccess={async () => {
            setFailTarget(null);
            await refresh();
          }}
        />
      ) : null}
      {mapTarget && mapPoint ? (
        <LocationMapDialog
          point={mapPoint}
          title={`${mapTarget.order.order_number} · ${mapTarget.order.customer_name}`}
          description={mapTarget.order.address_description}
          externalNavigationUrl={googleMapsDirectionsUrl(mapPoint)}
          onClose={() => setMapTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function SummaryCard({
  label,
  value,
  loading,
}: {
  label: string;
  value: number | string | undefined;
  loading: boolean;
}) {
  return (
    <Grid size={{ xs: 12, sm: 6, xl: 3 }}>
      <Card variant="outlined">
        <CardContent>
          <Typography variant="body2" color="text.secondary">
            {label}
          </Typography>
          {loading ? (
            <Skeleton width={80} height={34} />
          ) : (
            <Typography variant="h4">{value ?? 0}</Typography>
          )}
        </CardContent>
      </Card>
    </Grid>
  );
}

function SectionTitle({ title, description }: { title: string; description: string }) {
  return (
    <Box>
      <Typography variant="h5">{title}</Typography>
      <Typography color="text.secondary">{description}</Typography>
    </Box>
  );
}

function ReadyOrderCard({
  order,
  language,
  onAssign,
}: {
  order: DeliveryOrder;
  language: string;
  onAssign: () => void;
}) {
  const { t } = useTranslation('delivery');
  return (
    <Card
      variant="outlined"
      data-testid="ready-delivery-order"
      data-order-number={order.order_number}
    >
      <CardContent>
        <Stack spacing={1.5}>
          <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
            <Box>
              <Typography variant="h6">{order.order_number}</Typography>
              <Typography color="text.secondary">
                {order.customer_name} · {order.customer_phone}
              </Typography>
            </Box>
            <Typography variant="h6" color="primary.main">
              {formatSyp(order.final_total_syp, language, t('syp'))}
            </Typography>
          </Stack>
          <Typography variant="body2">{order.address_description}</Typography>
          <Button variant="contained" startIcon={<AssignmentIndOutlinedIcon />} onClick={onAssign}>
            {t('readyOrders.assign')}
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}

function AssignmentCard({
  assignment,
  language,
  canReassign,
  onReassign,
}: {
  assignment: DeliveryAssignment;
  language: string;
  canReassign: boolean;
  onReassign: () => void;
}) {
  const { t } = useTranslation('delivery');
  return (
    <Card
      variant="outlined"
      data-testid="delivery-assignment"
      data-order-number={assignment.order.order_number}
    >
      <CardContent>
        <Grid container spacing={2} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 3 }}>
            <Typography variant="h6">{assignment.order.order_number}</Typography>
            <StatusChip status={assignment.status} />
          </Grid>
          <Grid size={{ xs: 12, sm: 6, md: 3 }}>
            <Typography variant="caption" color="text.secondary">
              {t('driver')}
            </Typography>
            <Typography>
              {assignment.driver.full_name || assignment.driver.employee_code}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('amountDue')}
            </Typography>
            <Typography sx={{ fontWeight: 700 }}>
              {formatSyp(assignment.amount_due_syp, language, t('syp'))}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('customer')}
            </Typography>
            <Typography>{assignment.order.customer_name}</Typography>
          </Grid>
          <Grid size={{ xs: 12, md: 2 }} sx={{ textAlign: 'end' }}>
            {canReassign ? (
              <Button startIcon={<ReplayOutlinedIcon />} onClick={onReassign}>
                {t('reassign')}
              </Button>
            ) : null}
          </Grid>
        </Grid>
        {assignment.failure_reason ? (
          <Alert severity="warning" sx={{ mt: 1.5 }}>
            {assignment.failure_reason}
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  );
}

function MyDeliveryCard({
  assignment,
  language,
  canUpdate,
  canCollect,
  starting,
  onStart,
  onComplete,
  onFail,
  onShowMap,
}: {
  assignment: DeliveryAssignment;
  language: string;
  canUpdate: boolean;
  canCollect: boolean;
  starting: boolean;
  onStart: () => void;
  onComplete: () => void;
  onFail: () => void;
  onShowMap: () => void;
}) {
  const { t } = useTranslation('delivery');
  const order = assignment.order;
  const whatsappUrl = `https://wa.me/${order.customer_phone.replace(/\D/g, '')}`;
  return (
    <Card
      variant="outlined"
      data-testid="my-delivery-assignment"
      data-order-number={order.order_number}
      sx={{
        height: '100%',
        borderInlineStart: '4px solid',
        borderInlineStartColor:
          assignment.status === 'out_for_delivery' ? 'warning.main' : 'primary.main',
      }}
    >
      <CardContent>
        <Stack spacing={2}>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'start' }}>
            <Box>
              <Typography variant="h5">{order.order_number}</Typography>
              <StatusChip status={assignment.status} />
            </Box>
            <Typography variant="h5" color="primary.main">
              {formatSyp(assignment.amount_due_syp, language, t('syp'))}
            </Typography>
          </Stack>
          <Box>
            <Typography variant="h6">{order.customer_name}</Typography>
            <Typography color="text.secondary">{order.customer_phone}</Typography>
          </Box>
          <Box sx={{ p: 1.5, borderRadius: 2, bgcolor: 'action.hover' }}>
            <Typography sx={{ fontWeight: 700 }}>{order.address_description}</Typography>
            <Typography variant="body2" color="text.secondary">
              {order.address_floor_or_landmark}
            </Typography>
          </Box>
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap' }}>
            <Button onClick={onShowMap} startIcon={<MapOutlinedIcon />}>
              {t('openMap')}
            </Button>
            <Button
              component="a"
              href={whatsappUrl}
              target="_blank"
              rel="noreferrer"
              color="success"
              startIcon={<WhatsAppIcon />}
            >
              {t('whatsapp')}
            </Button>
            <Button
              component="a"
              href={`tel:${order.customer_phone}`}
              startIcon={<PhoneOutlinedIcon />}
            >
              {t('call')}
            </Button>
          </Stack>
          {assignment.status === 'delivered' ? (
            <Alert severity="success">
              {t('collectedValue', {
                value: formatSyp(assignment.collected_amount_syp ?? '0', language, t('syp')),
              })}
            </Alert>
          ) : null}
          {assignment.failure_reason ? (
            <Alert severity="warning">{assignment.failure_reason}</Alert>
          ) : null}
          {canUpdate && assignment.status === 'assigned' ? (
            <Stack direction="row" spacing={1}>
              <Button
                fullWidth
                variant="contained"
                startIcon={<RouteOutlinedIcon />}
                onClick={onStart}
                disabled={starting}
              >
                {t('start')}
              </Button>
              <Button color="error" onClick={onFail}>
                {t('fail')}
              </Button>
            </Stack>
          ) : null}
          {canUpdate && assignment.status === 'out_for_delivery' ? (
            <Stack direction="row" spacing={1}>
              <Button
                fullWidth
                variant="contained"
                color="success"
                startIcon={<CheckCircleOutlineRoundedIcon />}
                onClick={onComplete}
                disabled={!canCollect}
              >
                {t('complete')}
              </Button>
              <Button color="error" onClick={onFail}>
                {t('fail')}
              </Button>
            </Stack>
          ) : null}
        </Stack>
      </CardContent>
    </Card>
  );
}

function StatusChip({ status }: { status: DeliveryStatus }) {
  const { t } = useTranslation('delivery');
  const color =
    status === 'delivered'
      ? 'success'
      : status === 'failed'
        ? 'error'
        : status === 'out_for_delivery'
          ? 'warning'
          : 'info';
  return <Chip size="small" color={color} label={t(`status.${status}`)} />;
}

function StatusSelect({
  value,
  onChange,
}: {
  value: DeliveryStatus | 'all';
  onChange: (value: DeliveryStatus | 'all') => void;
}) {
  const { t } = useTranslation('delivery');
  return (
    <TextField
      select
      label={t('statusFilter')}
      value={value}
      onChange={(event) => onChange(event.target.value as DeliveryStatus | 'all')}
    >
      {(['all', 'assigned', 'out_for_delivery', 'delivered', 'failed'] as const).map((status) => (
        <MenuItem key={status} value={status}>
          {t(`status.${status}`)}
        </MenuItem>
      ))}
    </TextField>
  );
}

function PageControl({
  count = 0,
  page,
  onChange,
}: {
  count: number | undefined;
  page: number;
  onChange: (page: number) => void;
}) {
  if (count <= PAGE_SIZE) return null;
  return (
    <Pagination
      page={page}
      count={Math.ceil(count / PAGE_SIZE)}
      onChange={(_event, value) => onChange(value)}
      color="primary"
      sx={{ alignSelf: 'center' }}
    />
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <Stack spacing={1} sx={{ py: 4, alignItems: 'center', textAlign: 'center' }}>
      <LocalShippingOutlinedIcon color="primary" sx={{ fontSize: 48 }} />
      <Typography color="text.secondary">{text}</Typography>
    </Stack>
  );
}

function DeliverySkeleton() {
  return (
    <Stack spacing={1}>
      {[0, 1].map((item) => (
        <Card key={item} variant="outlined">
          <CardContent>
            <Skeleton height={28} width="35%" />
            <Skeleton width="65%" />
            <Skeleton height={40} />
          </CardContent>
        </Card>
      ))}
    </Stack>
  );
}

function AssignDialog({
  organizationId,
  order,
  drivers,
  onClose,
  onSuccess,
}: {
  organizationId: string;
  order: DeliveryOrder;
  drivers: DeliveryDriver[];
  onClose: () => void;
  onSuccess: () => Promise<void>;
}) {
  const { t } = useTranslation('delivery');
  const [driverId, setDriverId] = useState(drivers[0]?.id ?? '');
  const mutation = useMutation({
    mutationFn: () => deliveryApi.assignOrder(organizationId, order.id, driverId),
    onSuccess: async () => {
      toast.success(t('messages.assigned'));
      await onSuccess();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.error')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('assignDialog.title', { number: order.order_number })}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity="info">{t('assignDialog.message')}</Alert>
          <TextField
            select
            label={t('driver')}
            value={driverId}
            onChange={(event) => setDriverId(event.target.value)}
          >
            {drivers.map((driver) => (
              <MenuItem key={driver.id} value={driver.id}>
                {driver.full_name || driver.employee_code} · {driver.employee_code}
              </MenuItem>
            ))}
          </TextField>
          {drivers.length === 0 ? (
            <Alert severity="warning">{t('assignDialog.noDrivers')}</Alert>
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('back')}</Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={!driverId || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'assignDialog.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CompleteDialog({
  organizationId,
  assignment,
  onClose,
  onSuccess,
}: {
  organizationId: string;
  assignment: DeliveryAssignment;
  onClose: () => void;
  onSuccess: () => Promise<void>;
}) {
  const { t } = useTranslation('delivery');
  const [amount, setAmount] = useState(assignment.amount_due_syp);
  const [note, setNote] = useState('');
  const normalizedAmount = normalizeMoneyInput(amount);
  const differs = normalizedAmount !== normalizeMoneyInput(assignment.amount_due_syp);
  const mutation = useMutation({
    mutationFn: () =>
      deliveryApi.completeDelivery(organizationId, assignment.id, amount, note.trim()),
    onSuccess: async () => {
      toast.success(t('messages.completed'));
      await onSuccess();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.error')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('completeDialog.title')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity="info">
            {t('completeDialog.due', { value: assignment.amount_due_syp })}
          </Alert>
          <TextField
            type="number"
            label={t('completeDialog.collected')}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            slotProps={{ htmlInput: { min: 0, step: 0.01 } }}
          />
          <TextField
            label={t('completeDialog.note')}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            required={differs}
            multiline
            minRows={3}
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('back')}</Button>
        <Button
          variant="contained"
          color="success"
          onClick={() => mutation.mutate()}
          disabled={!normalizedAmount || (differs && !note.trim()) || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'completeDialog.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function normalizeMoneyInput(value: string): string | null {
  const match = /^(\d+)(?:\.(\d{0,2}))?$/.exec(value.trim());
  if (!match) return null;
  const whole = match[1]?.replace(/^0+(?=\d)/, '') || '0';
  const fraction = (match[2] ?? '').padEnd(2, '0');
  return `${whole}.${fraction}`;
}

function FailDialog({
  organizationId,
  assignment,
  onClose,
  onSuccess,
}: {
  organizationId: string;
  assignment: DeliveryAssignment;
  onClose: () => void;
  onSuccess: () => Promise<void>;
}) {
  const { t } = useTranslation('delivery');
  const [reason, setReason] = useState('');
  const mutation = useMutation({
    mutationFn: () => deliveryApi.failDelivery(organizationId, assignment.id, reason.trim()),
    onSuccess: async () => {
      toast.success(t('messages.failed'));
      await onSuccess();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.error')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('failDialog.title')}</DialogTitle>
      <DialogContent>
        <Alert severity="warning" sx={{ mt: 1, mb: 2 }}>
          {t('failDialog.message')}
        </Alert>
        <TextField
          autoFocus
          label={t('failDialog.reason')}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          multiline
          minRows={3}
          required
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('back')}</Button>
        <Button
          variant="contained"
          color="error"
          onClick={() => mutation.mutate()}
          disabled={!reason.trim() || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'failDialog.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
