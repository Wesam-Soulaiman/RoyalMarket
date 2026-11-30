import CheckCircleOutlineRoundedIcon from '@mui/icons-material/CheckCircleOutlineRounded';
import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import CloudDownloadOutlinedIcon from '@mui/icons-material/CloudDownloadOutlined';
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import ErrorOutlineRoundedIcon from '@mui/icons-material/ErrorOutlineRounded';
import UploadFileRoundedIcon from '@mui/icons-material/UploadFileRounded';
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
  IconButton,
  LinearProgress,
  Paper,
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
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  catalogApi,
  normalizeApiError,
  type ProductSpreadsheetResult,
  type ProductSpreadsheetRowStatus,
} from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { productQueryKey } from '@/features/catalog/products/productList';

type SpreadsheetMode = 'bulk' | 'import';

interface ProductSpreadsheetDialogProps {
  organizationId: string;
  canBulkUpdate: boolean;
  canImport: boolean;
  onClose: () => void;
}

const MAX_VISIBLE_ROWS = 100;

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

function csvCell(value: string | number) {
  const raw = String(value);
  const safe = /^[=+\-@]/.test(raw.trimStart()) ? `'${raw}` : raw;
  return `"${safe.replaceAll('"', '""')}"`;
}

function statusColor(status: ProductSpreadsheetRowStatus) {
  if (status === 'error') return 'error' as const;
  if (status === 'unchanged') return 'default' as const;
  if (status === 'changed') return 'warning' as const;
  return 'success' as const;
}

export default function ProductSpreadsheetDialog({
  organizationId,
  canBulkUpdate,
  canImport,
  onClose,
}: ProductSpreadsheetDialogProps) {
  const { t } = useTranslation('products');
  const queryClient = useQueryClient();
  const initialMode: SpreadsheetMode = canBulkUpdate ? 'bulk' : 'import';
  const [mode, setMode] = useState<SpreadsheetMode>(initialMode);
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<ProductSpreadsheetResult | null>(null);
  const [reason, setReason] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [applied, setApplied] = useState(false);

  const selectFile = (nextFile: File | undefined) => {
    if (!nextFile) return;
    if (!nextFile.name.toLowerCase().endsWith('.xlsx')) {
      toast.error(t('excel.invalidFile'));
      return;
    }
    setFile(nextFile);
    setResult(null);
    setApplied(false);
  };

  const dropzone = useDropzone({
    accept: {
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
    },
    multiple: false,
    maxSize: 5 * 1024 * 1024,
    onDropAccepted: (files) => selectFile(files[0]),
    onDropRejected: () => toast.error(t('excel.invalidFile')),
  });

  const previewMutation = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error('A file is required.');
      return mode === 'bulk'
        ? catalogApi.previewProductBulkUpdate(organizationId, file)
        : catalogApi.previewProductImport(organizationId, file);
    },
    onSuccess: (data) => {
      setResult(data);
      setApplied(false);
      if (data.summary.error_rows > 0) {
        toast.warning(t('excel.previewHasErrors', { count: data.summary.error_rows }));
      } else {
        toast.success(t('excel.previewSuccess'));
      }
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('excel.previewError'));
    },
  });

  const applyMutation = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error('A file is required.');
      return mode === 'bulk'
        ? catalogApi.applyProductBulkUpdate(organizationId, file, reason.trim())
        : catalogApi.applyProductImport(organizationId, file);
    },
    onSuccess: async (data) => {
      setResult(data);
      setApplied(true);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: productQueryKey(organizationId) }),
        queryClient.invalidateQueries({ queryKey: ['inventory'] }),
      ]);
      toast.success(t(mode === 'bulk' ? 'excel.bulkApplySuccess' : 'excel.importApplySuccess'));
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('excel.applyError'));
    },
  });

  const visibleRows = useMemo(() => result?.rows.slice(0, MAX_VISIBLE_ROWS) ?? [], [result]);
  const hasApplicableRows =
    mode === 'bulk'
      ? (result?.summary.changed_rows ?? 0) > 0
      : (result?.summary.ready_rows ?? 0) > 0;
  const canApply =
    Boolean(file && result) &&
    result?.summary.error_rows === 0 &&
    hasApplicableRows &&
    !applied &&
    (mode !== 'bulk' || reason.trim().length >= 3);
  const busy = previewMutation.isPending || applyMutation.isPending;

  const switchMode = (_event: React.SyntheticEvent, nextMode: SpreadsheetMode) => {
    setMode(nextMode);
    setFile(null);
    setResult(null);
    setReason('');
    setApplied(false);
  };

  const downloadTemplate = async () => {
    setDownloading(true);
    try {
      const blob =
        mode === 'bulk'
          ? await catalogApi.downloadProductBulkUpdateWorkbook(organizationId)
          : await catalogApi.downloadProductImportTemplate(organizationId);
      saveBlob(
        blob,
        mode === 'bulk' ? 'royal-market-bulk-product-update.xlsx' : 'royal-market-products.xlsx',
      );
    } catch (error) {
      const details = normalizeApiError(error);
      toast.error(details.message || t('excel.downloadError'));
    } finally {
      setDownloading(false);
    }
  };

  const downloadErrorReport = () => {
    if (!result) return;
    const rows = result.rows.filter((row) => row.errors.length > 0);
    const csv = [
      ['row', 'identifier', 'product', 'variant', 'warehouse', 'errors'],
      ...rows.map((row) => [
        row.row_number,
        row.identifier,
        row.product_name,
        row.variant_name,
        row.warehouse_code,
        row.errors.join(' | '),
      ]),
    ]
      .map((row) => row.map(csvCell).join(','))
      .join('\r\n');
    saveBlob(
      new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8' }),
      'royal-market-product-errors.csv',
    );
  };

  return (
    <Dialog open onClose={busy ? undefined : onClose} fullWidth maxWidth="lg">
      <DialogTitle sx={{ pb: 1 }}>
        <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
          <Box>
            <Typography variant="h5" component="span">
              {t('excel.title')}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {t('excel.subtitle')}
            </Typography>
          </Box>
          <IconButton aria-label={t('cancel')} disabled={busy} onClick={onClose}>
            <CloseRoundedIcon />
          </IconButton>
        </Stack>
      </DialogTitle>
      {busy ? <LinearProgress /> : <Divider />}
      <DialogContent>
        <Stack spacing={2.5}>
          {canBulkUpdate && canImport ? (
            <Tabs value={mode} onChange={switchMode} variant="fullWidth">
              <Tab value="bulk" label={t('excel.bulkTab')} disabled={busy} />
              <Tab value="import" label={t('excel.importTab')} disabled={busy} />
            </Tabs>
          ) : null}

          <Alert severity="info">
            {t(mode === 'bulk' ? 'excel.bulkDescription' : 'excel.importDescription')}
          </Alert>

          <Stack
            direction={{ xs: 'column', md: 'row' }}
            spacing={2}
            sx={{ alignItems: { md: 'stretch' } }}
          >
            <Paper
              variant="outlined"
              sx={{ p: 2.25, flex: 1, display: 'flex', flexDirection: 'column', gap: 1.5 }}
            >
              <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
                <CloudDownloadOutlinedIcon color="primary" />
                <Box>
                  <Typography variant="subtitle1">{t('excel.downloadTitle')}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {t(mode === 'bulk' ? 'excel.downloadBulkHint' : 'excel.downloadImportHint')}
                  </Typography>
                </Box>
              </Stack>
              <Box sx={{ flex: 1 }} />
              <Button
                variant="outlined"
                startIcon={<CloudDownloadOutlinedIcon />}
                disabled={downloading || busy}
                onClick={() => void downloadTemplate()}
              >
                {t(downloading ? 'excel.downloading' : 'excel.download')}
              </Button>
            </Paper>

            <Paper
              {...dropzone.getRootProps({
                role: 'button',
                'aria-label': t('excel.dropTitle'),
              })}
              variant="outlined"
              sx={{
                p: 2.25,
                flex: 1.4,
                minHeight: 156,
                cursor: busy ? 'default' : 'pointer',
                borderStyle: 'dashed',
                borderWidth: 2,
                borderColor: dropzone.isDragActive ? 'primary.main' : 'divider',
                bgcolor: (theme) =>
                  dropzone.isDragActive
                    ? alpha(theme.palette.primary.main, 0.06)
                    : 'background.paper',
                display: 'grid',
                placeItems: 'center',
                textAlign: 'center',
              }}
            >
              <input {...dropzone.getInputProps()} disabled={busy} />
              <Stack spacing={1} sx={{ alignItems: 'center' }}>
                {file ? (
                  <DescriptionOutlinedIcon color="primary" sx={{ fontSize: 38 }} />
                ) : (
                  <UploadFileRoundedIcon color="action" sx={{ fontSize: 38 }} />
                )}
                <Typography variant="subtitle1">
                  {file ? file.name : t('excel.dropTitle')}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {file
                    ? t('excel.fileSize', { size: (file.size / 1024).toFixed(1) })
                    : t('excel.dropHint')}
                </Typography>
                {file ? (
                  <Button
                    size="small"
                    onClick={(event) => {
                      event.stopPropagation();
                      setFile(null);
                      setResult(null);
                      setApplied(false);
                    }}
                  >
                    {t('excel.changeFile')}
                  </Button>
                ) : null}
              </Stack>
            </Paper>
          </Stack>

          {mode === 'bulk' ? (
            <TextField
              label={t('excel.reason')}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder={t('excel.reasonPlaceholder')}
              helperText={t('excel.reasonHint')}
              error={Boolean(reason) && reason.trim().length < 3}
              disabled={busy || applied}
              slotProps={{ htmlInput: { maxLength: 500 } }}
            />
          ) : null}

          <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
            <Button
              variant="contained"
              startIcon={<DescriptionOutlinedIcon />}
              disabled={!file || busy}
              onClick={() => previewMutation.mutate()}
            >
              {t(previewMutation.isPending ? 'excel.previewing' : 'excel.preview')}
            </Button>
          </Stack>

          {result ? (
            <Stack spacing={2}>
              <Divider />
              <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>
                <Chip label={t('excel.totalRows', { count: result.summary.total_rows })} />
                {mode === 'bulk' ? (
                  <>
                    <Chip
                      color="warning"
                      label={t('excel.changedRows', {
                        count: result.summary.changed_rows ?? 0,
                      })}
                    />
                    <Chip
                      variant="outlined"
                      label={t('excel.unchangedRows', {
                        count: result.summary.unchanged_rows ?? 0,
                      })}
                    />
                  </>
                ) : (
                  <>
                    <Chip
                      color="success"
                      label={t('excel.newProducts', {
                        count: result.summary.new_products ?? 0,
                      })}
                    />
                    <Chip
                      color="success"
                      variant="outlined"
                      label={t('excel.newVariants', {
                        count: result.summary.new_variants ?? 0,
                      })}
                    />
                  </>
                )}
                <Chip
                  color={result.summary.error_rows > 0 ? 'error' : 'success'}
                  icon={
                    result.summary.error_rows > 0 ? (
                      <ErrorOutlineRoundedIcon />
                    ) : (
                      <CheckCircleOutlineRoundedIcon />
                    )
                  }
                  label={t('excel.errorRows', { count: result.summary.error_rows })}
                />
              </Stack>

              {applied ? <Alert severity="success">{t('excel.appliedNotice')}</Alert> : null}
              {result.summary.error_rows > 0 ? (
                <Alert
                  severity="error"
                  action={
                    <Button
                      color="inherit"
                      size="small"
                      startIcon={<CloudDownloadOutlinedIcon />}
                      onClick={downloadErrorReport}
                    >
                      {t('excel.errorReport')}
                    </Button>
                  }
                >
                  {t('excel.fixErrors')}
                </Alert>
              ) : null}

              <TableContainer component={Paper} variant="outlined" sx={{ maxHeight: 430 }}>
                <Table stickyHeader size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('excel.row')}</TableCell>
                      <TableCell>{t('excel.product')}</TableCell>
                      <TableCell>{t('excel.variant')}</TableCell>
                      <TableCell>{t('excel.warehouse')}</TableCell>
                      <TableCell>{t('excel.status')}</TableCell>
                      <TableCell>{t('excel.details')}</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {visibleRows.map((row) => (
                      <TableRow key={row.row_number} hover>
                        <TableCell>{row.row_number}</TableCell>
                        <TableCell>{row.product_name || row.identifier || '—'}</TableCell>
                        <TableCell>{row.variant_name || '—'}</TableCell>
                        <TableCell>{row.warehouse_code || '—'}</TableCell>
                        <TableCell>
                          <Chip
                            size="small"
                            color={statusColor(row.status)}
                            label={t(`excel.statuses.${row.status}`)}
                          />
                        </TableCell>
                        <TableCell sx={{ minWidth: 280 }}>
                          {row.errors.length > 0 ? (
                            <Stack spacing={0.5}>
                              {row.errors.map((error) => (
                                <Typography key={error} variant="caption" color="error.main">
                                  {error}
                                </Typography>
                              ))}
                            </Stack>
                          ) : row.changes.length > 0 ? (
                            <Stack spacing={0.5}>
                              {row.changes.map((change) => (
                                <Typography key={change.field} variant="caption">
                                  {t(`excel.fields.${change.field}`, {
                                    defaultValue: change.field,
                                  })}
                                  :{' '}
                                  <Box component="span" color="text.secondary">
                                    {change.before || '—'}
                                  </Box>{' '}
                                  → {change.after || '—'}
                                </Typography>
                              ))}
                            </Stack>
                          ) : (
                            <Typography variant="caption" color="text.secondary">
                              {t(
                                row.status === 'ready' ? 'excel.readyToImport' : 'excel.noChanges',
                              )}
                            </Typography>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
              {result.rows.length > MAX_VISIBLE_ROWS ? (
                <Alert severity="info">
                  {t('excel.rowsLimited', {
                    shown: MAX_VISIBLE_ROWS,
                    total: result.rows.length,
                  })}
                </Alert>
              ) : null}
            </Stack>
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2.5 }}>
        <Button color="inherit" disabled={busy} onClick={onClose}>
          {t(applied ? 'excel.close' : 'cancel')}
        </Button>
        <Tooltip
          title={
            result?.summary.error_rows
              ? t('excel.applyBlockedErrors')
              : mode === 'bulk' && reason.trim().length < 3
                ? t('excel.applyBlockedReason')
                : ''
          }
        >
          <span>
            <Button
              variant="contained"
              color="success"
              startIcon={<CheckCircleOutlineRoundedIcon />}
              disabled={!canApply || busy}
              onClick={() => applyMutation.mutate()}
            >
              {t(applyMutation.isPending ? 'excel.applying' : 'excel.apply')}
            </Button>
          </span>
        </Tooltip>
      </DialogActions>
    </Dialog>
  );
}
