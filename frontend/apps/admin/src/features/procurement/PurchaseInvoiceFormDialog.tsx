import AddRoundedIcon from '@mui/icons-material/AddRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Grid,
  IconButton,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import {
  normalizeApiError,
  procurementApi,
  type PurchaseInvoice,
  type PurchaseInvoiceWritePayload,
  type PurchaseVariantOption,
} from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

import { DatePickerInput } from '@/components/inputs/DatePickerInput';

interface PurchaseInvoiceFormDialogProps {
  organizationId: string;
  invoice?: PurchaseInvoice;
  onClose: () => void;
}

interface EditableLine {
  key: string;
  variantId: string;
  quantity: string;
  unitCostUsd: string;
  nearestExpiryDate: string;
  notes: string;
}

export default function PurchaseInvoiceFormDialog({
  organizationId,
  invoice,
  onClose,
}: PurchaseInvoiceFormDialogProps) {
  const { t, i18n } = useTranslation('purchases');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const queryClient = useQueryClient();
  const [supplierId, setSupplierId] = useState(invoice?.supplier.id ?? '');
  const [warehouseId, setWarehouseId] = useState(invoice?.warehouse ?? '');
  const [supplierInvoiceNumber, setSupplierInvoiceNumber] = useState(
    invoice?.supplier_invoice_number ?? '',
  );
  const [invoiceDate, setInvoiceDate] = useState(
    invoice?.invoice_date ?? new Date().toISOString().slice(0, 10),
  );
  const [discountUsd, setDiscountUsd] = useState(invoice?.discount_usd ?? '0.0000');
  const [paidUsd, setPaidUsd] = useState(invoice?.paid_usd ?? '0.0000');
  const [notes, setNotes] = useState(invoice?.notes ?? '');
  const [lines, setLines] = useState<EditableLine[]>(
    invoice?.lines.map((line) => ({
      key: line.id,
      variantId: line.variant,
      quantity: line.quantity,
      unitCostUsd: line.unit_cost_usd,
      nearestExpiryDate: line.nearest_expiry_date ?? '',
      notes: line.notes,
    })) ?? [],
  );

  const supplierQuery = useQuery({
    queryKey: ['procurement', organizationId, 'supplier-options'],
    queryFn: () => procurementApi.getSuppliers(organizationId, { page_size: 100, is_active: true }),
  });
  const variantQuery = useQuery({
    queryKey: ['procurement', organizationId, 'variant-options'],
    queryFn: () => procurementApi.getVariants(organizationId, { page_size: 100 }),
  });
  const warehouseQuery = useQuery({
    queryKey: ['procurement', organizationId, 'warehouse-options'],
    queryFn: () => procurementApi.getWarehouses(organizationId),
  });
  const suppliers = supplierQuery.data?.results ?? [];
  const variants = variantQuery.data?.results ?? [];
  const warehouses = warehouseQuery.data?.results ?? [];
  const selectedWarehouseId =
    warehouseId ||
    warehouses.find((warehouse) => warehouse.is_default)?.id ||
    warehouses[0]?.id ||
    '';

  const subtotal = useMemo(
    () => lines.reduce((sum, line) => sum + Number(line.quantity) * Number(line.unitCostUsd), 0),
    [lines],
  );
  const total = subtotal - Number(discountUsd || 0);
  const remaining = total - Number(paidUsd || 0);
  const duplicateVariants = new Set(lines.map((line) => line.variantId)).size !== lines.length;
  const linesValid =
    lines.length > 0 &&
    lines.every(
      (line) =>
        line.variantId &&
        Number.isFinite(Number(line.quantity)) &&
        Number(line.quantity) > 0 &&
        Number.isFinite(Number(line.unitCostUsd)) &&
        Number(line.unitCostUsd) >= 0,
    ) &&
    !duplicateVariants;
  const amountsValid =
    Number(discountUsd) >= 0 &&
    Number(discountUsd) <= subtotal &&
    Number(paidUsd) >= 0 &&
    Number(paidUsd) <= total;
  const formValid = Boolean(
    supplierId && selectedWarehouseId && invoiceDate && linesValid && amountsValid,
  );

  const mutation = useMutation({
    mutationFn: (payload: PurchaseInvoiceWritePayload) =>
      invoice
        ? procurementApi.updateInvoice(organizationId, invoice.id, payload)
        : procurementApi.createInvoice(organizationId, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['procurement', organizationId] });
      toast.success(t(invoice ? 'updateSuccess' : 'createSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('saveError')),
  });

  const updateLine = (key: string, changes: Partial<EditableLine>) => {
    setLines((current) =>
      current.map((line) => (line.key === key ? { ...line, ...changes } : line)),
    );
  };

  const addLine = () => {
    const used = new Set(lines.map((line) => line.variantId));
    const variant = variants.find((option) => !used.has(option.id));
    setLines((current) => [
      ...current,
      {
        key: crypto.randomUUID(),
        variantId: variant?.id ?? '',
        quantity: '1.000',
        unitCostUsd: variant?.current_cost_usd ?? '0.0000',
        nearestExpiryDate: '',
        notes: '',
      },
    ]);
  };

  const selectVariant = (line: EditableLine, variantId: string) => {
    const variant = variants.find((option) => option.id === variantId);
    updateLine(line.key, {
      variantId,
      ...(variant ? { unitCostUsd: variant.current_cost_usd } : {}),
    });
  };

  const submit = () => {
    if (!formValid) return;
    mutation.mutate({
      supplier_id: supplierId,
      warehouse_id: selectedWarehouseId,
      supplier_invoice_number: supplierInvoiceNumber.trim(),
      invoice_date: invoiceDate,
      discount_usd: discountUsd,
      paid_usd: paidUsd,
      notes: notes.trim(),
      lines: lines.map((line, index) => ({
        variant_id: line.variantId,
        quantity: line.quantity,
        unit_cost_usd: line.unitCostUsd,
        nearest_expiry_date: line.nearestExpiryDate || null,
        notes: line.notes.trim(),
        sort_order: index,
      })),
    });
  };

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="xl">
      <DialogTitle>{t(invoice ? 'editInvoice' : 'createInvoice')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ pt: 1 }}>
          {(supplierQuery.isError || variantQuery.isError || warehouseQuery.isError) && (
            <Alert severity="error">{t('optionsLoadError')}</Alert>
          )}
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 4 }}>
              <SearchSelect
                label={t('supplier')}
                value={supplierId}
                options={suppliers.map((supplier) => ({
                  value: supplier.id,
                  label: isArabic ? supplier.name_ar : supplier.name_en,
                  keywords: [supplier.name_ar, supplier.name_en],
                }))}
                onChange={(value) => setSupplierId(value ?? '')}
                required
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <SearchSelect
                label={t('warehouse')}
                value={selectedWarehouseId}
                options={warehouses.map((warehouse) => ({
                  value: warehouse.id,
                  label: `${isArabic ? warehouse.name_ar : warehouse.name_en} · ${warehouse.code}`,
                  keywords: [warehouse.name_ar, warehouse.name_en, warehouse.code],
                }))}
                onChange={(value) => setWarehouseId(value ?? '')}
                required
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                label={t('supplierInvoiceNumber')}
                value={supplierInvoiceNumber}
                onChange={(event) => setSupplierInvoiceNumber(event.target.value)}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <DatePickerInput
                name="purchase-invoice-date"
                label={t('invoiceDate')}
                value={invoiceDate}
                onChange={setInvoiceDate}
                required
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                type="number"
                label={t('discountUsd')}
                value={discountUsd}
                onChange={(event) => setDiscountUsd(event.target.value)}
                error={Number(discountUsd) < 0 || Number(discountUsd) > subtotal}
                slotProps={{ htmlInput: { min: 0, step: 0.0001 } }}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                type="number"
                label={t('paidUsd')}
                value={paidUsd}
                onChange={(event) => setPaidUsd(event.target.value)}
                error={Number(paidUsd) < 0 || Number(paidUsd) > total}
                slotProps={{ htmlInput: { min: 0, step: 0.0001 } }}
              />
            </Grid>
          </Grid>

          <Divider />
          <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
            <Box>
              <Typography variant="h6">{t('invoiceLines')}</Typography>
              <Typography variant="body2" color="text.secondary">
                {t('invoiceLinesHint')}
              </Typography>
            </Box>
            <Button
              startIcon={<AddRoundedIcon />}
              onClick={addLine}
              disabled={variantQuery.isLoading || lines.length >= variants.length}
            >
              {t('addLine')}
            </Button>
          </Stack>
          {lines.length === 0 ? <Alert severity="info">{t('noLines')}</Alert> : null}
          {duplicateVariants ? <Alert severity="error">{t('duplicateVariant')}</Alert> : null}
          <Stack spacing={1.5}>
            {lines.map((line, index) => (
              <CardLine
                key={line.key}
                line={line}
                index={index}
                variants={variants}
                isArabic={isArabic}
                onChange={(changes) => updateLine(line.key, changes)}
                onSelectVariant={(variantId) => selectVariant(line, variantId)}
                onRemove={() =>
                  setLines((current) => current.filter((item) => item.key !== line.key))
                }
              />
            ))}
          </Stack>

          <Grid container spacing={2}>
            <Grid size={{ xs: 12, lg: 7 }}>
              <TextField
                label={t('notes')}
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                multiline
                minRows={4}
              />
            </Grid>
            <Grid size={{ xs: 12, lg: 5 }}>
              <Stack spacing={1} sx={{ p: 2, borderRadius: 3, bgcolor: 'action.hover' }}>
                <AmountRow label={t('subtotal')} value={subtotal} />
                <AmountRow label={t('discount')} value={Number(discountUsd || 0)} />
                <Divider />
                <AmountRow label={t('total')} value={total} strong />
                <AmountRow label={t('paid')} value={Number(paidUsd || 0)} />
                <AmountRow label={t('remaining')} value={remaining} strong />
              </Stack>
            </Grid>
          </Grid>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('cancel')}
        </Button>
        <Button variant="contained" onClick={submit} disabled={!formValid || mutation.isPending}>
          {t(mutation.isPending ? 'saving' : 'saveDraft')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CardLine({
  line,
  index,
  variants,
  isArabic,
  onChange,
  onSelectVariant,
  onRemove,
}: {
  line: EditableLine;
  index: number;
  variants: PurchaseVariantOption[];
  isArabic: boolean;
  onChange: (changes: Partial<EditableLine>) => void;
  onSelectVariant: (variantId: string) => void;
  onRemove: () => void;
}) {
  const { t } = useTranslation('purchases');
  return (
    <Box sx={{ p: 2, border: '1px solid', borderColor: 'divider', borderRadius: 3 }}>
      <Grid container spacing={1.5} sx={{ alignItems: 'center' }}>
        <Grid size={{ xs: 12, lg: 4 }}>
          <SearchSelect
            label={t('productVariant')}
            value={line.variantId}
            options={variants.map((variant) => ({
              value: variant.id,
              label: `${isArabic ? variant.product_name_ar : variant.product_name_en} · ${isArabic ? variant.variant_name_ar : variant.variant_name_en}${variant.sku ? ` · ${variant.sku}` : ''}`,
              keywords: [
                variant.product_name_ar,
                variant.product_name_en,
                variant.variant_name_ar,
                variant.variant_name_en,
                variant.sku ?? '',
              ],
            }))}
            onChange={(value) => onSelectVariant(value ?? '')}
            required
          />
        </Grid>
        <Grid size={{ xs: 6, sm: 3, lg: 1.5 }}>
          <TextField
            type="number"
            label={t('quantity')}
            value={line.quantity}
            onChange={(event) => onChange({ quantity: event.target.value })}
            error={!Number.isFinite(Number(line.quantity)) || Number(line.quantity) <= 0}
            slotProps={{ htmlInput: { min: 0.001, step: 0.001 } }}
          />
        </Grid>
        <Grid size={{ xs: 6, sm: 3, lg: 2 }}>
          <TextField
            type="number"
            label={t('unitCostUsd')}
            value={line.unitCostUsd}
            onChange={(event) => onChange({ unitCostUsd: event.target.value })}
            error={!Number.isFinite(Number(line.unitCostUsd)) || Number(line.unitCostUsd) < 0}
            slotProps={{ htmlInput: { min: 0, step: 0.0001 } }}
          />
        </Grid>
        <Grid size={{ xs: 10, sm: 5, lg: 2.5 }}>
          <DatePickerInput
            name={`purchase-line-${index}-nearest-expiry-date`}
            label={t('nearestExpiry')}
            value={line.nearestExpiryDate}
            onChange={(value) => onChange({ nearestExpiryDate: value })}
          />
        </Grid>
        <Grid size={{ xs: 10, sm: 5, lg: 1.5 }}>
          <Stack>
            <Typography variant="caption" color="text.secondary">
              {t('lineTotal')}
            </Typography>
            <Typography variant="subtitle2">
              ${formatAmount(Number(line.quantity) * Number(line.unitCostUsd))}
            </Typography>
          </Stack>
        </Grid>
        <Grid size={{ xs: 2, sm: 2, lg: 0.5 }} sx={{ textAlign: 'end' }}>
          <IconButton aria-label={t('removeLine', { index: index + 1 })} onClick={onRemove}>
            <DeleteOutlineRoundedIcon fontSize="small" />
          </IconButton>
        </Grid>
      </Grid>
    </Box>
  );
}

function AmountRow({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: number;
  strong?: boolean;
}) {
  return (
    <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
      <Typography
        color={strong ? 'text.primary' : 'text.secondary'}
        sx={{ fontWeight: strong ? 700 : 400 }}
      >
        {label}
      </Typography>
      <Typography sx={{ fontWeight: strong ? 750 : 500 }}>${formatAmount(value)}</Typography>
    </Stack>
  );
}

function formatAmount(value: number): string {
  if (!Number.isFinite(value)) return '0.0000';
  return value.toFixed(4);
}
