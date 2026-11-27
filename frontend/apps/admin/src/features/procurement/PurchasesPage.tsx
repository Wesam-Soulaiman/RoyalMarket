import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CancelOutlinedIcon from '@mui/icons-material/CancelOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import InventoryOutlinedIcon from '@mui/icons-material/InventoryOutlined';
import LocalShippingOutlinedIcon from '@mui/icons-material/LocalShippingOutlined';
import PaidOutlinedIcon from '@mui/icons-material/PaidOutlined';
import ReceiptLongOutlinedIcon from '@mui/icons-material/ReceiptLongOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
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
  procurementApi,
  type PurchaseInvoice,
  type PurchaseInvoiceStatus,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import PurchaseInvoiceFormDialog from '@/features/procurement/PurchaseInvoiceFormDialog';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;

export default function PurchasesPage() {
  const { t, i18n } = useTranslation('purchases');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canCreate = hasPermission(membership, 'purchases.create');
  const canUpdate = hasPermission(membership, 'purchases.update');
  const canReceive = hasPermission(membership, 'purchases.receive');
  const canCancel = hasPermission(membership, 'purchases.cancel');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [statusFilter, setStatusFilter] = useState<PurchaseInvoiceStatus | 'all'>('all');
  const [formTarget, setFormTarget] = useState<PurchaseInvoice | 'new' | null>(null);
  const [detailsTarget, setDetailsTarget] = useState<PurchaseInvoice | null>(null);
  const [receiveTarget, setReceiveTarget] = useState<PurchaseInvoice | null>(null);
  const [cancelTarget, setCancelTarget] = useState<PurchaseInvoice | null>(null);

  const rootKey = ['procurement', organizationId] as const;
  const query = useQuery({
    queryKey: [...rootKey, 'invoices', page, deferredSearch, statusFilter],
    queryFn: () =>
      procurementApi.getInvoices(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(statusFilter !== 'all' ? { status: statusFilter } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const summaryQuery = useQuery({
    queryKey: [...rootKey, 'summary'],
    queryFn: () => procurementApi.getSummary(organizationId),
    enabled: Boolean(organizationId),
  });
  const invoices = query.data?.results ?? [];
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
            <ReceiptLongOutlinedIcon />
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
        {canCreate ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setFormTarget('new')}
          >
            {t('addInvoice')}
          </Button>
        ) : null}
      </Stack>

      <Grid container spacing={2}>
        <SummaryCard
          label={t('activeSuppliers')}
          value={summaryQuery.data?.suppliers}
          icon={<LocalShippingOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('draftInvoices')}
          value={summaryQuery.data?.drafts}
          icon={<ReceiptLongOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('receivedInvoices')}
          value={summaryQuery.data?.received}
          icon={<InventoryOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
        <SummaryCard
          label={t('outstandingUsd')}
          value={
            summaryQuery.data ? formatUsd(summaryQuery.data.outstanding_usd, language) : undefined
          }
          icon={<PaidOutlinedIcon />}
          loading={summaryQuery.isLoading}
        />
      </Grid>

      <Card sx={{ position: 'relative' }}>
        {query.isFetching && !query.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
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
                    setStatusFilter(event.target.value as PurchaseInvoiceStatus | 'all');
                    setPage(1);
                  }}
                >
                  {(['all', 'draft', 'received', 'cancelled'] as const).map((value) => (
                    <MenuItem key={value} value={value}>
                      {t(`status.${value}`)}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>

            {query.isLoading ? <InvoiceSkeleton /> : null}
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
                <ReceiptLongOutlinedIcon color="primary" sx={{ fontSize: 54 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : null}

            <Stack spacing={1.25}>
              {invoices.map((invoice) => (
                <InvoiceCard
                  key={invoice.id}
                  invoice={invoice}
                  language={language}
                  isArabic={isArabic}
                  canUpdate={canUpdate}
                  canReceive={canReceive}
                  canCancel={canCancel}
                  onDetails={() => setDetailsTarget(invoice)}
                  onEdit={() => setFormTarget(invoice)}
                  onReceive={() => setReceiveTarget(invoice)}
                  onCancel={() => setCancelTarget(invoice)}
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
      </Card>

      {formTarget ? (
        <PurchaseInvoiceFormDialog
          organizationId={organizationId}
          {...(formTarget === 'new' ? {} : { invoice: formTarget })}
          onClose={() => setFormTarget(null)}
        />
      ) : null}
      {detailsTarget ? (
        <InvoiceDetailsDialog invoice={detailsTarget} onClose={() => setDetailsTarget(null)} />
      ) : null}
      {receiveTarget ? (
        <ReceiveDialog
          organizationId={organizationId}
          invoice={receiveTarget}
          rootKey={rootKey}
          onClose={() => setReceiveTarget(null)}
        />
      ) : null}
      {cancelTarget ? (
        <CancelDialog
          organizationId={organizationId}
          invoice={cancelTarget}
          rootKey={rootKey}
          onClose={() => setCancelTarget(null)}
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
      <Card variant="outlined">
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
                <Skeleton width={60} height={32} />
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

function InvoiceCard({
  invoice,
  language,
  isArabic,
  canUpdate,
  canReceive,
  canCancel,
  onDetails,
  onEdit,
  onReceive,
  onCancel,
}: {
  invoice: PurchaseInvoice;
  language: string;
  isArabic: boolean;
  canUpdate: boolean;
  canReceive: boolean;
  canCancel: boolean;
  onDetails: () => void;
  onEdit: () => void;
  onReceive: () => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation('purchases');
  return (
    <Card variant="outlined" sx={{ '&:hover': { borderColor: 'primary.main' } }}>
      <CardContent>
        <Grid container spacing={2} sx={{ alignItems: 'center' }}>
          <Grid size={{ xs: 12, md: 4 }}>
            <Typography variant="h6">
              {invoice.supplier_invoice_number || t('invoiceShort', { id: invoice.id.slice(0, 8) })}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {isArabic ? invoice.supplier.name_ar : invoice.supplier.name_en}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {new Intl.DateTimeFormat(language, { dateStyle: 'medium' }).format(
                new Date(`${invoice.invoice_date}T00:00:00`),
              )}
            </Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('lines')}
            </Typography>
            <Typography variant="subtitle1">{invoice.lines.length}</Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Typography variant="caption" color="text.secondary">
              {t('total')}
            </Typography>
            <Typography variant="subtitle1">{formatUsd(invoice.total_usd, language)}</Typography>
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <StatusChip status={invoice.status} />
          </Grid>
          <Grid size={{ xs: 6, md: 2 }}>
            <Stack direction="row" spacing={0.25} sx={{ justifyContent: 'flex-end' }}>
              <Tooltip title={t('viewDetails')}>
                <IconButton size="small" onClick={onDetails}>
                  <VisibilityOutlinedIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              {invoice.status === 'draft' && canUpdate ? (
                <Tooltip title={t('edit')}>
                  <IconButton size="small" onClick={onEdit}>
                    <EditOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {invoice.status === 'draft' && canReceive ? (
                <Tooltip title={t('receive')}>
                  <IconButton size="small" color="success" onClick={onReceive}>
                    <InventoryOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              ) : null}
              {invoice.status === 'draft' && canCancel ? (
                <Tooltip title={t('cancelInvoice')}>
                  <IconButton size="small" color="error" onClick={onCancel}>
                    <CancelOutlinedIcon fontSize="small" />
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

function StatusChip({ status }: { status: PurchaseInvoiceStatus }) {
  const { t } = useTranslation('purchases');
  const color = status === 'received' ? 'success' : status === 'cancelled' ? 'error' : 'warning';
  return <Chip size="small" color={color} label={t(`status.${status}`)} />;
}

function InvoiceDetailsDialog({
  invoice,
  onClose,
}: {
  invoice: PurchaseInvoice;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation('purchases');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="lg">
      <DialogTitle>{t('invoiceDetails')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, sm: 4 }}>
              <Typography variant="caption" color="text.secondary">
                {t('supplier')}
              </Typography>
              <Typography>
                {isArabic ? invoice.supplier.name_ar : invoice.supplier.name_en}
              </Typography>
            </Grid>
            <Grid size={{ xs: 12, sm: 4 }}>
              <Typography variant="caption" color="text.secondary">
                {t('supplierInvoiceNumber')}
              </Typography>
              <Typography>{invoice.supplier_invoice_number || '—'}</Typography>
            </Grid>
            <Grid size={{ xs: 12, sm: 4 }}>
              <StatusChip status={invoice.status} />
            </Grid>
          </Grid>
          <Box sx={{ overflowX: 'auto' }}>
            <Table sx={{ minWidth: 760 }}>
              <TableHead>
                <TableRow>
                  <TableCell>{t('productVariant')}</TableCell>
                  <TableCell>{t('quantity')}</TableCell>
                  <TableCell>{t('unitCostUsd')}</TableCell>
                  <TableCell>{t('lineTotal')}</TableCell>
                  <TableCell>{t('nearestExpiry')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {invoice.lines.map((line) => (
                  <TableRow key={line.id}>
                    <TableCell>
                      {isArabic ? line.product_name_ar : line.product_name_en} ·{' '}
                      {isArabic ? line.variant_name_ar : line.variant_name_en}
                    </TableCell>
                    <TableCell>{line.quantity}</TableCell>
                    <TableCell>{formatUsd(line.unit_cost_usd, language)}</TableCell>
                    <TableCell>{formatUsd(line.line_total_usd, language)}</TableCell>
                    <TableCell>{line.nearest_expiry_date ?? '—'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
          <Divider />
          <Stack direction="row" sx={{ justifyContent: 'flex-end', gap: 3 }}>
            <Typography>
              {t('total')}: {formatUsd(invoice.total_usd, language)}
            </Typography>
            <Typography>
              {t('remaining')}: {formatUsd(invoice.remaining_usd, language)}
            </Typography>
          </Stack>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('close')}</Button>
      </DialogActions>
    </Dialog>
  );
}

function ReceiveDialog({
  organizationId,
  invoice,
  rootKey,
  onClose,
}: {
  organizationId: string;
  invoice: PurchaseInvoice;
  rootKey: readonly string[];
  onClose: () => void;
}) {
  const { t } = useTranslation('purchases');
  const queryClient = useQueryClient();
  const [idempotencyKey] = useState(() => crypto.randomUUID());
  const mutation = useMutation({
    mutationFn: () => procurementApi.receiveInvoice(organizationId, invoice.id, idempotencyKey),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      await queryClient.invalidateQueries({ queryKey: ['inventory', organizationId] });
      toast.success(t('receiveSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('receiveError')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('receiveTitle')}</DialogTitle>
      <DialogContent>
        <Alert severity="warning" sx={{ mt: 1 }}>
          {t('receiveMessage')}
        </Alert>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          color="success"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
        >
          {t(mutation.isPending ? 'receiving' : 'confirmReceive')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CancelDialog({
  organizationId,
  invoice,
  rootKey,
  onClose,
}: {
  organizationId: string;
  invoice: PurchaseInvoice;
  rootKey: readonly string[];
  onClose: () => void;
}) {
  const { t } = useTranslation('purchases');
  const queryClient = useQueryClient();
  const [reason, setReason] = useState('');
  const mutation = useMutation({
    mutationFn: () => procurementApi.cancelInvoice(organizationId, invoice.id, reason.trim()),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(t('cancelSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('cancelError')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('cancelTitle')}</DialogTitle>
      <DialogContent>
        <TextField
          autoFocus
          label={t('cancellationReason')}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          multiline
          minRows={3}
          required
          sx={{ mt: 1 }}
        />
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          color="error"
          onClick={() => mutation.mutate()}
          disabled={!reason.trim() || mutation.isPending}
        >
          {t(mutation.isPending ? 'cancelling' : 'confirmCancel')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function InvoiceSkeleton() {
  return (
    <Stack spacing={1.25} aria-hidden>
      {[1, 2, 3, 4].map((item) => (
        <Skeleton key={item} height={108} borderRadius={14} />
      ))}
    </Stack>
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
