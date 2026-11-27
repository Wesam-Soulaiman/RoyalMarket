import DoneAllRoundedIcon from '@mui/icons-material/DoneAllRounded';
import PrintOutlinedIcon from '@mui/icons-material/PrintOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Grid,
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
  Typography,
} from '@mui/material';
import {
  inventoryApi,
  normalizeApiError,
  type StockCountLine,
  type StockCountLineStatus,
  type StockCountLineUpdatePayload,
  type StockCountSession,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

const PAGE_SIZE = 20;

interface StockCountLinesDialogProps {
  organizationId: string;
  sessionId: string;
  canCount: boolean;
  canApprove: boolean;
  onClose: () => void;
}

export default function StockCountLinesDialog({
  organizationId,
  sessionId,
  canCount,
  canApprove,
  onClose,
}: StockCountLinesDialogProps) {
  const { t, i18n } = useTranslation('stockCounts');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [lineStatus, setLineStatus] = useState<StockCountLineStatus>('all');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const rootKey = ['inventory', organizationId, 'stock-counts'] as const;

  const sessionQuery = useQuery({
    queryKey: [...rootKey, 'detail', sessionId],
    queryFn: () => inventoryApi.getStockCount(organizationId, sessionId),
  });
  const lineQueryKey = [...rootKey, 'lines', sessionId, page, deferredSearch, lineStatus] as const;
  const linesQuery = useQuery({
    queryKey: lineQueryKey,
    queryFn: () =>
      inventoryApi.getStockCountLines(organizationId, sessionId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(lineStatus !== 'all' ? { line_status: lineStatus } : {}),
      }),
    placeholderData: keepPreviousData,
  });
  const session = sessionQuery.data;
  const lines = linesQuery.data?.results ?? [];
  const pageCount = Math.max(1, Math.ceil((linesQuery.data?.count ?? 0) / PAGE_SIZE));
  const editable = session?.status === 'draft' && canCount;
  const readyToApprove = Boolean(
    session &&
    session.status === 'draft' &&
    session.line_count > 0 &&
    session.counted_count === session.line_count,
  );

  const completeMutation = useMutation({
    mutationFn: () => inventoryApi.completeStockCount(organizationId, sessionId),
    onSuccess: async () => {
      setConfirmOpen(false);
      await queryClient.invalidateQueries({ queryKey: ['inventory', organizationId] });
      toast.success(t('completeSuccess'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('completeError')),
  });

  const invalidateAfterSave = async () => {
    await queryClient.invalidateQueries({ queryKey: rootKey });
  };

  return (
    <>
      <Dialog open onClose={onClose} fullWidth maxWidth="xl" scroll="paper">
        <DialogTitle>{session?.title ?? t('sessionDetails')}</DialogTitle>
        <DialogContent sx={{ position: 'relative' }}>
          {(sessionQuery.isFetching || linesQuery.isFetching) &&
          !(sessionQuery.isLoading || linesQuery.isLoading) ? (
            <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
          ) : null}
          <Stack spacing={2.5} sx={{ pt: 1 }}>
            {sessionQuery.isError || linesQuery.isError ? (
              <Alert severity="error">{t('detailsLoadError')}</Alert>
            ) : null}
            {session ? (
              <SessionHeader session={session} isArabic={isArabic} />
            ) : (
              <Skeleton height={96} borderRadius={16} />
            )}
            {session?.status === 'draft' ? (
              <Alert severity={readyToApprove ? 'success' : 'info'}>
                {readyToApprove
                  ? t('readyToApprove')
                  : t('countProgressHint', {
                      counted: session.counted_count,
                      total: session.line_count,
                    })}
              </Alert>
            ) : null}
            {session?.status === 'cancelled' ? (
              <Alert severity="warning">
                {t('cancelledReason', { reason: session.cancellation_reason })}
              </Alert>
            ) : null}
            <Grid container spacing={1.5} className="no-print">
              <Grid size={{ xs: 12, md: 8 }}>
                <TextField
                  value={search}
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setPage(1);
                  }}
                  placeholder={t('lineSearchPlaceholder')}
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
                  label={t('lineStatusLabel')}
                  value={lineStatus}
                  onChange={(event) => {
                    setLineStatus(event.target.value as StockCountLineStatus);
                    setPage(1);
                  }}
                >
                  {(['all', 'uncounted', 'counted', 'variance', 'matched'] as const).map(
                    (value) => (
                      <MenuItem key={value} value={value}>
                        {t(`lineStatus.${value}`)}
                      </MenuItem>
                    ),
                  )}
                </TextField>
              </Grid>
            </Grid>
            {linesQuery.isLoading ? (
              <Stack spacing={1}>
                {Array.from({ length: 6 }, (_, index) => (
                  <Skeleton key={index} height={58} borderRadius={10} />
                ))}
              </Stack>
            ) : lines.length === 0 ? (
              <Alert severity="info">{t('noLines')}</Alert>
            ) : (
              <CountLinesForm
                key={lines
                  .map((line) => `${line.id}:${line.counted_quantity ?? ''}:${line.reason}`)
                  .join('|')}
                organizationId={organizationId}
                sessionId={sessionId}
                lines={lines}
                editable={editable}
                isArabic={isArabic}
                onSaved={invalidateAfterSave}
              />
            )}
            {pageCount > 1 ? (
              <Stack className="no-print" sx={{ alignItems: 'center' }}>
                <Pagination
                  page={page}
                  count={pageCount}
                  onChange={(_event, value) => setPage(value)}
                />
              </Stack>
            ) : null}
          </Stack>
        </DialogContent>
        <DialogActions className="no-print">
          <Button
            startIcon={<PrintOutlinedIcon />}
            onClick={() =>
              window.open(
                `/api/v1/organizations/${organizationId}/inventory/counts/${sessionId}/report/?lang=${isArabic ? 'ar' : 'en'}`,
                '_blank',
                'noopener,noreferrer',
              )
            }
          >
            {t('print')}
          </Button>
          <Box sx={{ flex: 1 }} />
          <Button color="inherit" onClick={onClose}>
            {t('close')}
          </Button>
          {session?.status === 'draft' && canApprove ? (
            <Button
              variant="contained"
              color="success"
              startIcon={<DoneAllRoundedIcon />}
              onClick={() => setConfirmOpen(true)}
              disabled={!readyToApprove}
            >
              {t('approveCount')}
            </Button>
          ) : null}
        </DialogActions>
      </Dialog>
      <Dialog open={confirmOpen} onClose={() => setConfirmOpen(false)} fullWidth maxWidth="sm">
        <DialogTitle>{t('approveTitle')}</DialogTitle>
        <DialogContent>
          <Alert severity="warning" sx={{ mt: 1 }}>
            {t('approveWarning', { count: session?.variance_count ?? 0 })}
          </Alert>
        </DialogContent>
        <DialogActions>
          <Button
            color="inherit"
            onClick={() => setConfirmOpen(false)}
            disabled={completeMutation.isPending}
          >
            {t('back')}
          </Button>
          <Button
            variant="contained"
            color="success"
            onClick={() => completeMutation.mutate()}
            disabled={completeMutation.isPending}
          >
            {t(completeMutation.isPending ? 'approving' : 'confirmApproval')}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}

function SessionHeader({ session, isArabic }: { session: StockCountSession; isArabic: boolean }) {
  const { t } = useTranslation('stockCounts');
  const language = isArabic ? 'ar-SY' : 'en-US';
  return (
    <Box sx={{ p: 2, border: '1px solid', borderColor: 'divider', borderRadius: 3 }}>
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} divider={<Divider flexItem />}>
        <Box sx={{ minWidth: 150 }}>
          <Typography variant="caption" color="text.secondary">
            {t('code')}
          </Typography>
          <Typography variant="subtitle2" dir="ltr">
            {session.code}
          </Typography>
        </Box>
        <Box sx={{ minWidth: 180 }}>
          <Typography variant="caption" color="text.secondary">
            {t('warehouse')}
          </Typography>
          <Typography variant="subtitle2">
            {isArabic ? session.warehouse_name_ar : session.warehouse_name_en}
          </Typography>
        </Box>
        <Box sx={{ minWidth: 150 }}>
          <Typography variant="caption" color="text.secondary">
            {t('snapshotAt')}
          </Typography>
          <Typography variant="subtitle2">
            {new Intl.DateTimeFormat(language, { dateStyle: 'medium', timeStyle: 'short' }).format(
              new Date(session.snapshot_at),
            )}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
          <StatusChip status={session.status} />
          <Chip
            size="small"
            variant="outlined"
            label={`${session.counted_count}/${session.line_count}`}
          />
        </Stack>
      </Stack>
    </Box>
  );
}

function StatusChip({ status }: { status: StockCountSession['status'] }) {
  const { t } = useTranslation('stockCounts');
  const color = status === 'completed' ? 'success' : status === 'cancelled' ? 'error' : 'warning';
  return <Chip size="small" color={color} label={t(`status.${status}`)} />;
}

interface EditableRow {
  id: string;
  countedQuantity: string;
  reason: string;
}

function CountLinesForm({
  organizationId,
  sessionId,
  lines,
  editable,
  isArabic,
  onSaved,
}: {
  organizationId: string;
  sessionId: string;
  lines: StockCountLine[];
  editable: boolean;
  isArabic: boolean;
  onSaved: () => Promise<void>;
}) {
  const { t } = useTranslation('stockCounts');
  const [rows, setRows] = useState<EditableRow[]>(
    lines.map((line) => ({
      id: line.id,
      countedQuantity: line.counted_quantity ?? '',
      reason: line.reason,
    })),
  );
  const mutation = useMutation({
    mutationFn: (payload: StockCountLineUpdatePayload[]) =>
      inventoryApi.updateStockCountLines(organizationId, sessionId, payload),
    onSuccess: async () => {
      await onSaved();
      toast.success(t('saveLinesSuccess'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('saveLinesError')),
  });

  const updateRow = (id: string, values: Partial<EditableRow>) => {
    setRows((current) => current.map((row) => (row.id === id ? { ...row, ...values } : row)));
  };
  const validation = rows.map((row) => {
    const line = lines.find((item) => item.id === row.id)!;
    if (row.countedQuantity === '') return { quantity: false, reason: false };
    const counted = Number(row.countedQuantity);
    const quantity = !Number.isFinite(counted) || counted < 0;
    const difference = counted - Number(line.expected_on_hand);
    return { quantity, reason: !quantity && difference !== 0 && !row.reason.trim() };
  });
  const invalid = validation.some((item) => item.quantity || item.reason);

  const submit = () => {
    if (invalid) return;
    mutation.mutate(
      rows.map((row) => ({
        line_id: row.id,
        counted_quantity: row.countedQuantity === '' ? null : row.countedQuantity,
        reason: row.reason.trim(),
      })),
    );
  };

  return (
    <Stack spacing={1.5}>
      <Box sx={{ overflowX: 'auto' }}>
        <Table sx={{ minWidth: 1020 }}>
          <TableHead>
            <TableRow>
              <TableCell>{t('product')}</TableCell>
              <TableCell>{t('expected')}</TableCell>
              <TableCell>{t('reserved')}</TableCell>
              <TableCell sx={{ minWidth: 150 }}>{t('counted')}</TableCell>
              <TableCell>{t('difference')}</TableCell>
              <TableCell sx={{ minWidth: 260 }}>{t('varianceReason')}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {lines.map((line, index) => {
              const row = rows[index]!;
              const counted = row.countedQuantity === '' ? null : Number(row.countedQuantity);
              const difference = counted === null ? null : counted - Number(line.expected_on_hand);
              return (
                <TableRow key={line.id}>
                  <TableCell>
                    <Typography variant="subtitle2">
                      {isArabic ? line.product_name_ar : line.product_name_en}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {isArabic ? line.variant_name_ar : line.variant_name_en}
                      {line.sku ? ` · ${line.sku}` : ''}
                    </Typography>
                  </TableCell>
                  <TableCell>{line.expected_on_hand}</TableCell>
                  <TableCell>{line.reserved_at_snapshot}</TableCell>
                  <TableCell>
                    <TextField
                      type="number"
                      size="small"
                      value={row.countedQuantity}
                      onChange={(event) =>
                        updateRow(row.id, { countedQuantity: event.target.value })
                      }
                      disabled={!editable}
                      error={validation[index]?.quantity}
                      slotProps={{ htmlInput: { min: 0, step: 0.001 } }}
                    />
                  </TableCell>
                  <TableCell>
                    <Typography
                      sx={{
                        fontWeight: 700,
                        color:
                          difference === null || difference === 0
                            ? 'text.secondary'
                            : difference > 0
                              ? 'success.main'
                              : 'error.main',
                      }}
                    >
                      {difference === null ? '—' : formatDifference(difference)}
                    </Typography>
                  </TableCell>
                  <TableCell>
                    <TextField
                      size="small"
                      value={row.reason}
                      onChange={(event) => updateRow(row.id, { reason: event.target.value })}
                      disabled={!editable}
                      error={validation[index]?.reason}
                      helperText={validation[index]?.reason ? t('reasonRequired') : undefined}
                      placeholder={difference && difference !== 0 ? t('reasonPlaceholder') : ''}
                    />
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </Box>
      {editable ? (
        <Stack
          className="no-print"
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1}
          sx={{ justifyContent: 'flex-end' }}
        >
          <Button
            color="inherit"
            onClick={() =>
              setRows((current) =>
                current.map((row, index) => ({
                  ...row,
                  countedQuantity: lines[index]?.expected_on_hand ?? row.countedQuantity,
                  reason: '',
                })),
              )
            }
          >
            {t('fillExpected')}
          </Button>
          <Button variant="contained" onClick={submit} disabled={invalid || mutation.isPending}>
            {t(mutation.isPending ? 'saving' : 'saveCurrentPage')}
          </Button>
        </Stack>
      ) : null}
    </Stack>
  );
}

function formatDifference(value: number): string {
  const formatted = Math.abs(value).toFixed(3);
  if (value > 0) return `+${formatted}`;
  if (value < 0) return `-${formatted}`;
  return '0.000';
}
