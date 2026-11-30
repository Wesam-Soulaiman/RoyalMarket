import PrintOutlinedIcon from '@mui/icons-material/PrintOutlined';
import TaskAltOutlinedIcon from '@mui/icons-material/TaskAltOutlined';
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  LinearProgress,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { normalizeApiError, ordersApi, type CustomerOrder } from '@royalmarket/api-client';
import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

interface DraftLine {
  quantity: string;
  reason: string;
}

export default function OrderPickingDialog({
  organizationId,
  order,
  language,
  onClose,
  onUpdated,
}: {
  organizationId: string;
  order: CustomerOrder;
  language: 'ar' | 'en';
  onClose: () => void;
  onUpdated: (order: CustomerOrder) => void;
}) {
  const { t } = useTranslation('orders');
  const [currentOrder, setCurrentOrder] = useState(order);
  const [draft, setDraft] = useState<Record<string, DraftLine>>(() =>
    Object.fromEntries(
      order.lines.map((line) => [
        line.id,
        {
          quantity: line.fulfilled_quantity ?? line.requested_quantity,
          reason: line.adjustment_reason,
        },
      ]),
    ),
  );
  const validationError = (() => {
    for (const line of currentOrder.lines) {
      const entry = draft[line.id];
      if (!entry || entry.quantity === '' || Number(entry.quantity) < 0)
        return t('picking.invalid');
      if (Number(entry.quantity) !== Number(line.requested_quantity) && !entry.reason.trim()) {
        return t('picking.reasonRequired');
      }
    }
    return '';
  })();

  const saveMutation = useMutation({
    mutationFn: () =>
      ordersApi.reviewLines(organizationId, currentOrder.id, {
        lines: currentOrder.lines.map((line) => ({
          line_id: line.id,
          fulfilled_quantity: draft[line.id]?.quantity ?? line.requested_quantity,
          reason: draft[line.id]?.reason.trim() ?? '',
        })),
      }),
    onSuccess: (updated) => {
      setCurrentOrder(updated);
      onUpdated(updated);
      toast.success(t('picking.saved'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('actionError')),
  });
  const readyMutation = useMutation({
    mutationFn: () => ordersApi.markReady(organizationId, currentOrder.id),
    onSuccess: (updated) => {
      setCurrentOrder(updated);
      onUpdated(updated);
      toast.success(t('picking.readySuccess'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('actionError')),
  });
  const isReady = currentOrder.status === 'ready';
  const allReviewed = currentOrder.reviewed_line_count === currentOrder.lines.length;
  const hasUnsavedChanges = currentOrder.lines.some((line) => {
    const entry = draft[line.id];
    return (
      Number(entry?.quantity) !== Number(line.fulfilled_quantity ?? line.requested_quantity) ||
      entry?.reason.trim() !== line.adjustment_reason
    );
  });
  const openReport = (kind: 'picking' | 'invoice') => {
    const url =
      kind === 'picking'
        ? ordersApi.getPickingReportUrl(organizationId, currentOrder.id, language)
        : ordersApi.getInvoiceReportUrl(organizationId, currentOrder.id, language);
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  return (
    <Dialog
      open
      onClose={saveMutation.isPending || readyMutation.isPending ? undefined : onClose}
      fullWidth
      maxWidth="lg"
    >
      {(saveMutation.isPending || readyMutation.isPending) && <LinearProgress />}
      <DialogTitle>{t('picking.title', { number: currentOrder.order_number })}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity={isReady ? 'success' : 'info'}>
            {isReady ? t('picking.readyMessage') : t('picking.description')}
          </Alert>
          {currentOrder.lines.map((line) => {
            const entry = draft[line.id] ?? { quantity: line.requested_quantity, reason: '' };
            const changed = Number(entry.quantity) !== Number(line.requested_quantity);
            return (
              <Stack
                key={line.id}
                data-testid="picking-line"
                data-variant-id={line.variant_id}
                direction={{ xs: 'column', md: 'row' }}
                spacing={1.5}
                sx={{
                  p: 2,
                  border: '1px solid',
                  borderColor: 'divider',
                  borderRadius: 2,
                  alignItems: { md: 'center' },
                }}
              >
                <Stack sx={{ flex: 1, minWidth: 230 }}>
                  <Typography sx={{ fontWeight: 700 }}>
                    {language === 'ar' ? line.product_name_ar : line.product_name_en}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {language === 'ar' ? line.variant_name_ar : line.variant_name_en} ·{' '}
                    {line.sku || line.barcode}
                  </Typography>
                  <Typography variant="body2">
                    {t('picking.requested')}: {line.requested_quantity} {line.unit}
                  </Typography>
                </Stack>
                <TextField
                  type="number"
                  label={t('picking.actual')}
                  value={entry.quantity}
                  disabled={isReady}
                  onChange={(event) =>
                    setDraft((value) => ({
                      ...value,
                      [line.id]: { ...entry, quantity: event.target.value },
                    }))
                  }
                  slotProps={{ htmlInput: { min: 0, step: 0.001 } }}
                  sx={{ width: { md: 170 } }}
                />
                <TextField
                  label={t('picking.changeReason')}
                  value={entry.reason}
                  disabled={isReady || !changed}
                  required={changed}
                  onChange={(event) =>
                    setDraft((value) => ({
                      ...value,
                      [line.id]: { ...entry, reason: event.target.value },
                    }))
                  }
                  sx={{ flex: 1, minWidth: 240 }}
                />
              </Stack>
            );
          })}
          {validationError && !isReady ? <Alert severity="warning">{validationError}</Alert> : null}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap', gap: 1 }}>
        <Button onClick={() => openReport('picking')} startIcon={<PrintOutlinedIcon />}>
          {t('picking.printSheet')}
        </Button>
        {isReady ? (
          <Button
            onClick={() => openReport('invoice')}
            variant="contained"
            startIcon={<PrintOutlinedIcon />}
          >
            {t('picking.printInvoice')}
          </Button>
        ) : (
          <>
            <Button
              onClick={() => saveMutation.mutate()}
              disabled={
                Boolean(validationError) || saveMutation.isPending || readyMutation.isPending
              }
            >
              {t(saveMutation.isPending ? 'saving' : 'picking.saveReview')}
            </Button>
            <Button
              variant="contained"
              color="success"
              startIcon={<TaskAltOutlinedIcon />}
              onClick={() => readyMutation.mutate()}
              disabled={
                !allReviewed ||
                hasUnsavedChanges ||
                saveMutation.isPending ||
                readyMutation.isPending
              }
            >
              {t('picking.markReady')}
            </Button>
          </>
        )}
        <Button color="inherit" onClick={onClose}>
          {t('close')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
