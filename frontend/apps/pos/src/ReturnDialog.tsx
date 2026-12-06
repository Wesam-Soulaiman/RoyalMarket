import PrintRoundedIcon from '@mui/icons-material/PrintRounded';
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
  InputAdornment,
  Skeleton,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import {
  normalizeApiError,
  posApi,
  type POSReturn,
  type POSReturnCondition,
  type POSSale,
  type POSSaleLine,
  type POSShift,
} from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useMemo, useState, type FormEvent } from 'react';

import { tr, type POSLanguage } from '@/language';
import { estimateLineRefund } from '@/returnUtils';

interface ReturnSelection {
  quantity: string;
  condition: POSReturnCondition;
}

export function ReturnDialog({
  language,
  organizationId,
  shift,
  onClose,
  onCompleted,
}: {
  language: POSLanguage;
  organizationId: string;
  shift: POSShift;
  onClose: () => void;
  onCompleted: (returnRecord: POSReturn) => void;
}) {
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedSale, setSelectedSale] = useState<POSSale | null>(null);
  const [reason, setReason] = useState('');
  const [selections, setSelections] = useState<Record<string, ReturnSelection>>({});
  const sales = useQuery({
    queryKey: ['pos', organizationId, 'return-search', searchTerm],
    queryFn: () => posApi.getSales(organizationId, searchTerm),
    enabled: searchTerm.length >= 2 && !selectedSale,
  });
  const selectedLines = useMemo(
    () =>
      selectedSale?.lines
        .map((line) => ({ line, selection: selections[line.id] }))
        .filter(isSelectedReturn) ?? [],
    [selectedSale, selections],
  );
  const estimatedRefund = selectedLines.reduce(
    (sum, item) => sum + estimateLineRefund(item.line, item.selection.quantity),
    0,
  );
  const returnMutation = useMutation({
    mutationFn: () => {
      if (!selectedSale) throw new Error('Select a sale first.');
      return posApi.createReturn(organizationId, selectedSale.id, {
        shift_id: shift.id,
        reason: reason.trim(),
        lines: selectedLines.map(({ line, selection }) => ({
          sale_line_id: line.id,
          quantity: selection.quantity,
          condition: selection.condition,
        })),
      });
    },
    onSuccess: onCompleted,
  });

  const chooseSale = (sale: POSSale) => {
    setSelectedSale(sale);
    setSelections(
      Object.fromEntries(
        sale.lines
          .filter((line) => Number(line.remaining_returnable_quantity) > 0)
          .map((line) => [line.id, { quantity: '0', condition: 'saleable' }]),
      ),
    );
  };

  return (
    <Dialog open onClose={returnMutation.isPending ? undefined : onClose} fullWidth maxWidth="md">
      <DialogTitle>{tr(language, 'مرتجع فاتورة كاشير', 'Return a POS sale')}</DialogTitle>
      <DialogContent>
        {!selectedSale ? (
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Stack
              component="form"
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1}
              onSubmit={(event: FormEvent) => {
                event.preventDefault();
                setSearchTerm(searchInput.trim());
              }}
            >
              <TextField
                autoFocus
                label={tr(language, 'رقم الفاتورة أو الباركود', 'Receipt number or barcode')}
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <SearchRoundedIcon />
                      </InputAdornment>
                    ),
                  },
                }}
              />
              <Button type="submit" variant="contained" disabled={searchInput.trim().length < 2}>
                {tr(language, 'بحث', 'Search')}
              </Button>
            </Stack>
            {sales.isPending && searchTerm ? (
              <Stack spacing={1}>
                <Skeleton height={68} />
                <Skeleton height={68} />
              </Stack>
            ) : sales.isError ? (
              <Alert severity="error">{normalizeApiError(sales.error).message}</Alert>
            ) : sales.data?.results.length ? (
              <Stack divider={<Divider flexItem />}>
                {sales.data.results.map((sale) => (
                  <Button
                    key={sale.id}
                    className="return-search-row"
                    color="inherit"
                    disabled={sale.status === 'refunded'}
                    onClick={() => chooseSale(sale)}
                  >
                    <Box sx={{ textAlign: 'start' }}>
                      <Typography sx={{ fontWeight: 800 }}>{sale.sale_number}</Typography>
                      <Typography variant="caption" color="text.secondary">
                        {new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY' : 'en-GB', {
                          dateStyle: 'medium',
                          timeStyle: 'short',
                        }).format(new Date(sale.completed_at))}
                      </Typography>
                    </Box>
                    <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                      {sale.status !== 'completed' ? (
                        <Chip
                          size="small"
                          color={sale.status === 'refunded' ? 'default' : 'warning'}
                          label={
                            sale.status === 'refunded'
                              ? tr(language, 'مرتجعة بالكامل', 'Fully returned')
                              : tr(language, 'مرتجعة جزئيًا', 'Partially returned')
                          }
                        />
                      ) : null}
                      <Typography sx={{ fontWeight: 800 }}>{money(sale.total_syp)} ل.س</Typography>
                    </Stack>
                  </Button>
                ))}
              </Stack>
            ) : searchTerm ? (
              <Typography color="text.secondary">
                {tr(language, 'لم يتم العثور على فاتورة مطابقة.', 'No matching sale was found.')}
              </Typography>
            ) : null}
          </Stack>
        ) : (
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <Box>
                <Typography variant="h6">{selectedSale.sale_number}</Typography>
                <Typography variant="body2" color="text.secondary">
                  {tr(language, 'قيمة الفاتورة', 'Sale total')}: {money(selectedSale.total_syp)} ل.س
                </Typography>
              </Box>
              <Button
                onClick={() => {
                  setSelectedSale(null);
                  setSelections({});
                  returnMutation.reset();
                }}
              >
                {tr(language, 'تغيير الفاتورة', 'Change sale')}
              </Button>
            </Stack>
            <Divider />
            {selectedSale.lines
              .filter((line) => Number(line.remaining_returnable_quantity) > 0)
              .map((line) => {
                const selection = selections[line.id] ?? {
                  quantity: '0',
                  condition: 'saleable' as const,
                };
                return (
                  <Box key={line.id} className="return-line-card">
                    <Box>
                      <Typography sx={{ fontWeight: 800 }}>
                        {language === 'ar' ? line.product_name_ar : line.product_name_en}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {language === 'ar' ? line.variant_name_ar : line.variant_name_en} ·{' '}
                        {line.barcode || line.sku}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        {tr(language, 'المتاح للإرجاع', 'Returnable')}:{' '}
                        {quantity(line.remaining_returnable_quantity)}
                      </Typography>
                    </Box>
                    <TextField
                      label={tr(language, 'كمية المرتجع', 'Return quantity')}
                      type="number"
                      value={selection.quantity}
                      onChange={(event) =>
                        setSelections((current) => ({
                          ...current,
                          [line.id]: { ...selection, quantity: event.target.value },
                        }))
                      }
                      slotProps={{
                        htmlInput: {
                          min: 0,
                          max: line.remaining_returnable_quantity,
                          step: line.sale_type === 'weight' ? 0.001 : 1,
                        },
                      }}
                    />
                    <SearchSelect
                      size="small"
                      value={selection.condition}
                      label={tr(language, 'حالة المنتج', 'Item condition')}
                      options={[
                        {
                          value: 'saleable',
                          label: tr(
                            language,
                            'صالح للبيع — يعاد للمخزون',
                            'Saleable — restore stock',
                          ),
                        },
                        {
                          value: 'damaged',
                          label: tr(language, 'تالف — لا يعاد للمخزون', 'Damaged — do not restore'),
                        },
                      ]}
                      onChange={(condition) =>
                        setSelections((current) => ({
                          ...current,
                          [line.id]: {
                            ...selection,
                            condition: condition as POSReturnCondition,
                          },
                        }))
                      }
                    />
                    <Typography sx={{ minWidth: 120, textAlign: 'end', fontWeight: 800 }}>
                      {money(estimateLineRefund(line, selection.quantity))} ل.س
                    </Typography>
                  </Box>
                );
              })}
            <TextField
              label={tr(language, 'سبب المرتجع', 'Return reason')}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              multiline
              minRows={2}
            />
            <Box className="return-total-card">
              <Typography>{tr(language, 'المبلغ النقدي المسترد', 'Cash refund')}</Typography>
              <Typography variant="h4">{money(estimatedRefund)} ل.س</Typography>
            </Box>
            {estimatedRefund > Number(shift.expected_cash_syp) ? (
              <Alert severity="error">
                {tr(
                  language,
                  'النقد المتوقع في الدرج لا يكفي لتنفيذ هذا المرتجع.',
                  'The expected drawer cash is not enough for this refund.',
                )}
              </Alert>
            ) : null}
            {returnMutation.error ? (
              <Alert severity="error">{normalizeApiError(returnMutation.error).message}</Alert>
            ) : null}
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={returnMutation.isPending}>
          {tr(language, 'إلغاء', 'Cancel')}
        </Button>
        {selectedSale ? (
          <Button
            color="warning"
            variant="contained"
            disabled={
              !selectedLines.length ||
              !reason.trim() ||
              estimatedRefund > Number(shift.expected_cash_syp) ||
              returnMutation.isPending
            }
            onClick={() => returnMutation.mutate()}
          >
            {returnMutation.isPending
              ? tr(language, 'جارٍ تنفيذ المرتجع…', 'Processing return…')
              : tr(language, 'تأكيد المرتجع ورد النقد', 'Confirm return and refund')}
          </Button>
        ) : null}
      </DialogActions>
    </Dialog>
  );
}

export function ReturnReceiptDialog({
  language,
  returnRecord,
  organizationName,
  onClose,
}: {
  language: POSLanguage;
  returnRecord: POSReturn | null;
  organizationName: string;
  onClose: () => void;
}) {
  return (
    <Dialog open={Boolean(returnRecord)} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle className="no-print">
        {tr(language, 'تم تنفيذ المرتجع', 'Return completed')}
      </DialogTitle>
      <DialogContent>
        {returnRecord ? (
          <Box id="thermal-receipt" className="thermal-receipt">
            <Typography className="receipt-store">{organizationName}</Typography>
            <Typography>{tr(language, 'سند مرتجع نقدي', 'Cash return receipt')}</Typography>
            <Divider className="receipt-divider" />
            <ReturnPair
              label={tr(language, 'رقم المرتجع', 'Return')}
              value={returnRecord.return_number}
            />
            <ReturnPair
              label={tr(language, 'التاريخ', 'Date')}
              value={new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY' : 'en-GB', {
                dateStyle: 'short',
                timeStyle: 'short',
              }).format(new Date(returnRecord.processed_at))}
            />
            <ReturnPair
              label={tr(language, 'الموظف', 'Cashier')}
              value={returnRecord.processed_by_name}
            />
            <Divider className="receipt-divider" />
            <Stack spacing={1}>
              {returnRecord.lines.map((line) => (
                <Box key={line.id}>
                  <Typography sx={{ fontWeight: 800 }}>
                    {language === 'ar' ? line.product_name_ar : line.product_name_en}
                  </Typography>
                  <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
                    <Typography variant="body2">
                      {quantity(line.quantity)} × {money(line.unit_refund_syp)}
                    </Typography>
                    <Typography variant="body2" sx={{ fontWeight: 800 }}>
                      {money(line.refund_amount_syp)}
                    </Typography>
                  </Stack>
                </Box>
              ))}
            </Stack>
            <Divider className="receipt-divider" />
            <ReturnPair
              label={tr(language, 'إجمالي المبلغ المسترد', 'Total refund')}
              value={`${money(returnRecord.total_refund_syp)} ل.س`}
              strong
            />
            <Typography className="receipt-thanks">{returnRecord.reason}</Typography>
          </Box>
        ) : null}
      </DialogContent>
      <DialogActions className="no-print">
        <Button onClick={onClose}>{tr(language, 'إغلاق', 'Close')}</Button>
        <Button variant="contained" startIcon={<PrintRoundedIcon />} onClick={() => window.print()}>
          {tr(language, 'طباعة سند المرتجع', 'Print return receipt')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function ReturnPair({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: string;
  strong?: boolean;
}) {
  return (
    <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
      <Typography sx={{ fontWeight: strong ? 900 : 500 }}>{label}</Typography>
      <Typography sx={{ fontWeight: strong ? 900 : 650 }}>{value}</Typography>
    </Stack>
  );
}

function isSelectedReturn(item: {
  line: POSSaleLine;
  selection: ReturnSelection | undefined;
}): item is { line: POSSaleLine; selection: ReturnSelection } {
  return item.selection !== undefined && Number(item.selection.quantity) > 0;
}

function money(value: number | string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return '0';
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(number);
}

function quantity(value: number | string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return '0';
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 }).format(number);
}
