import AssignmentReturnOutlinedIcon from '@mui/icons-material/AssignmentReturnOutlined';
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControlLabel,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import {
  normalizeApiError,
  ordersApi,
  type CustomerOrder,
  type OrderReturnCondition,
} from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { formatSyp } from '@/features/orders/orderUtils';
import { estimateLineRefund } from '@/features/orders/orderReturnUtils';

interface ReturnLineFormValue {
  quantity: string;
  condition: OrderReturnCondition;
}

interface OrderReturnDialogProps {
  organizationId: string;
  order: CustomerOrder;
  language: string;
  rootKey: readonly string[];
  onClose: () => void;
}

export default function OrderReturnDialog({
  organizationId,
  order,
  language,
  rootKey,
  onClose,
}: OrderReturnDialogProps) {
  const { t } = useTranslation('orders');
  const queryClient = useQueryClient();
  const invoice = order.invoice;
  const returnableLines = useMemo(
    () => invoice?.lines.filter((line) => Number(line.remaining_returnable_quantity) > 0) ?? [],
    [invoice],
  );
  const [values, setValues] = useState<Record<string, ReturnLineFormValue>>(() =>
    Object.fromEntries(
      returnableLines.map((line) => [line.id, { quantity: '', condition: 'saleable' as const }]),
    ),
  );
  const [reason, setReason] = useState('');
  const [notes, setNotes] = useState('');
  const [refundDeliveryFee, setRefundDeliveryFee] = useState(false);

  const selectedLines = returnableLines.filter(
    (line) => Number(values[line.id]?.quantity ?? 0) > 0,
  );
  const allItemsReturned =
    returnableLines.length > 0 &&
    returnableLines.every(
      (line) =>
        Number(values[line.id]?.quantity ?? 0) === Number(line.remaining_returnable_quantity),
    );
  const invalidQuantity = selectedLines.some((line) => {
    const quantity = Number(values[line.id]?.quantity ?? 0);
    return !Number.isFinite(quantity) || quantity > Number(line.remaining_returnable_quantity);
  });
  const estimatedProductRefund = invoice
    ? selectedLines.reduce(
        (total, line) =>
          total + estimateLineRefund(invoice, line, values[line.id]?.quantity ?? '0'),
        0,
      )
    : 0;
  const estimatedTotal =
    estimatedProductRefund + (refundDeliveryFee ? Number(invoice?.delivery_fee_syp ?? 0) : 0);

  const mutation = useMutation({
    mutationFn: () =>
      ordersApi.createReturn(organizationId, order.id, {
        reason: reason.trim(),
        notes: notes.trim(),
        refund_delivery_fee: refundDeliveryFee,
        lines: selectedLines.map((line) => ({
          invoice_line_id: line.id,
          quantity: values[line.id]?.quantity ?? '0',
          condition: values[line.id]?.condition ?? 'saleable',
        })),
      }),
    onSuccess: async (createdReturn) => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(
        t('returns.success', {
          number: createdReturn.return_number,
          amount: formatSyp(createdReturn.total_refund_syp, language, t('syp')),
        }),
      );
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('returns.error')),
  });

  if (!invoice) return null;

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="md">
      <DialogTitle>
        <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
          <AssignmentReturnOutlinedIcon color="primary" />
          <Box>
            <Typography variant="h5">
              {t('returns.title', { number: order.order_number })}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {t('returns.subtitle', { invoice: invoice.invoice_number })}
            </Typography>
          </Box>
        </Stack>
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2.25} sx={{ pt: 1 }}>
          <Alert severity="info">{t('returns.stockHint')}</Alert>
          {returnableLines.length === 0 ? (
            <Alert severity="warning">{t('returns.noItems')}</Alert>
          ) : (
            returnableLines.map((line) => {
              const value = values[line.id] ?? { quantity: '', condition: 'saleable' };
              return (
                <Stack
                  key={line.id}
                  direction={{ xs: 'column', md: 'row' }}
                  spacing={1.5}
                  sx={{ p: 2, border: '1px solid', borderColor: 'divider', borderRadius: 2.5 }}
                >
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Typography variant="subtitle1">
                      {language.startsWith('ar') ? line.product_name_ar : line.product_name_en}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {language.startsWith('ar') ? line.variant_name_ar : line.variant_name_en}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {t('returns.remaining', { quantity: line.remaining_returnable_quantity })}
                    </Typography>
                  </Box>
                  <TextField
                    type="number"
                    label={t('returns.returnQuantity')}
                    value={value.quantity}
                    onChange={(event) =>
                      setValues((current) => ({
                        ...current,
                        [line.id]: { ...value, quantity: event.target.value },
                      }))
                    }
                    slotProps={{
                      htmlInput: {
                        min: 0,
                        max: line.remaining_returnable_quantity,
                        step: 0.001,
                      },
                    }}
                    error={Number(value.quantity) > Number(line.remaining_returnable_quantity)}
                    sx={{ width: { md: 170 } }}
                  />
                  <SearchSelect
                    label={t('returns.condition')}
                    value={value.condition}
                    options={(['saleable', 'damaged'] as const).map((condition) => ({
                      value: condition,
                      label: t(`returns.${condition}`),
                    }))}
                    onChange={(condition) =>
                      setValues((current) => ({
                        ...current,
                        [line.id]: {
                          ...value,
                          condition: condition as OrderReturnCondition,
                        },
                      }))
                    }
                    sx={{ width: { md: 210 } }}
                  />
                </Stack>
              );
            })
          )}

          <TextField
            label={t('returns.reason')}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required
            multiline
            minRows={2}
          />
          <TextField
            label={t('returns.notes')}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            multiline
            minRows={2}
          />
          <FormControlLabel
            control={
              <Checkbox
                checked={refundDeliveryFee}
                onChange={(event) => setRefundDeliveryFee(event.target.checked)}
                disabled={!allItemsReturned}
              />
            }
            label={t('returns.refundDelivery', {
              amount: formatSyp(invoice.delivery_fee_syp, language, t('syp')),
            })}
          />
          {!allItemsReturned ? (
            <Typography variant="caption" color="text.secondary">
              {t('returns.deliveryFullOnly')}
            </Typography>
          ) : null}
          <Divider />
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography color="text.secondary">{t('returns.estimatedRefund')}</Typography>
            <Typography variant="h5" color="primary.main">
              {formatSyp(estimatedTotal.toFixed(2), language, t('syp'))}
            </Typography>
          </Stack>
          <Typography variant="caption" color="text.secondary">
            {t('returns.estimateHint')}
          </Typography>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={
            mutation.isPending ||
            returnableLines.length === 0 ||
            selectedLines.length === 0 ||
            invalidQuantity ||
            !reason.trim()
          }
        >
          {t(mutation.isPending ? 'saving' : 'returns.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
