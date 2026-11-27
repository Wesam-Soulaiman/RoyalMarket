import AddTaskRoundedIcon from '@mui/icons-material/AddTaskRounded';
import {
  Alert,
  Autocomplete,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Grid,
  MenuItem,
  Stack,
  TextField,
} from '@mui/material';
import {
  inventoryApi,
  normalizeApiError,
  type StockCountCreatePayload,
  type StockCountScope,
  type StockCountVariantOption,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

interface StockCountCreateDialogProps {
  organizationId: string;
  onClose: () => void;
  onCreated: (sessionId: string) => void;
}

export default function StockCountCreateDialog({
  organizationId,
  onClose,
  onCreated,
}: StockCountCreateDialogProps) {
  const { t, i18n } = useTranslation('stockCounts');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const queryClient = useQueryClient();
  const [title, setTitle] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [scope, setScope] = useState<StockCountScope>('all');
  const [categoryId, setCategoryId] = useState('');
  const [selectedVariants, setSelectedVariants] = useState<StockCountVariantOption[]>([]);
  const [variantSearch, setVariantSearch] = useState('');
  const deferredVariantSearch = useDeferredValue(variantSearch);
  const [notes, setNotes] = useState('');

  const warehouseQuery = useQuery({
    queryKey: ['inventory', organizationId, 'stock-count-options', 'warehouses'],
    queryFn: () => inventoryApi.getStockCountWarehouses(organizationId),
  });
  const categoryQuery = useQuery({
    queryKey: ['inventory', organizationId, 'stock-count-options', 'categories'],
    queryFn: () => inventoryApi.getStockCountCategories(organizationId),
  });
  const warehouses = warehouseQuery.data?.results ?? [];
  const categories = categoryQuery.data?.results ?? [];
  const selectedWarehouseId =
    warehouseId ||
    warehouses.find((warehouse) => warehouse.is_default)?.id ||
    warehouses[0]?.id ||
    '';
  const variantQuery = useQuery({
    queryKey: [
      'inventory',
      organizationId,
      'stock-count-options',
      'variants',
      selectedWarehouseId,
      deferredVariantSearch,
    ],
    queryFn: () =>
      inventoryApi.getStockCountVariants(
        organizationId,
        selectedWarehouseId,
        deferredVariantSearch.trim(),
      ),
    enabled: scope === 'selected' && Boolean(selectedWarehouseId),
  });
  const variantOptions = variantQuery.data?.results ?? [];
  const formValid =
    Boolean(title.trim() && selectedWarehouseId) &&
    (scope !== 'category' || Boolean(categoryId)) &&
    (scope !== 'selected' || selectedVariants.length > 0);

  const mutation = useMutation({
    mutationFn: (payload: StockCountCreatePayload) =>
      inventoryApi.createStockCount(organizationId, payload),
    onSuccess: async (session) => {
      await queryClient.invalidateQueries({
        queryKey: ['inventory', organizationId, 'stock-counts'],
      });
      toast.success(t('createSuccess'));
      onCreated(session.id);
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('createError')),
  });

  const submit = () => {
    if (!formValid) return;
    mutation.mutate({
      warehouse_id: selectedWarehouseId,
      title: title.trim(),
      scope,
      ...(scope === 'category' ? { category_id: categoryId } : {}),
      ...(scope === 'selected'
        ? { variant_ids: selectedVariants.map((variant) => variant.variant_id) }
        : {}),
      notes: notes.trim(),
    });
  };

  const optionsFailed =
    warehouseQuery.isError ||
    categoryQuery.isError ||
    (scope === 'selected' && variantQuery.isError);

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="lg">
      <DialogTitle>{t('createTitle')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ pt: 1 }}>
          <Alert severity="info">{t('snapshotHint')}</Alert>
          {optionsFailed ? <Alert severity="error">{t('optionsLoadError')}</Alert> : null}
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('sessionTitle')}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                required
                autoFocus
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                select
                label={t('warehouse')}
                value={selectedWarehouseId}
                onChange={(event) => {
                  setWarehouseId(event.target.value);
                  setSelectedVariants([]);
                }}
                required
              >
                {warehouses.map((warehouse) => (
                  <MenuItem key={warehouse.id} value={warehouse.id}>
                    {isArabic ? warehouse.name_ar : warehouse.name_en} · {warehouse.code}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                select
                label={t('scopeLabel')}
                value={scope}
                onChange={(event) => {
                  setScope(event.target.value as StockCountScope);
                  setCategoryId('');
                  setSelectedVariants([]);
                }}
              >
                {(['all', 'category', 'selected'] as const).map((value) => (
                  <MenuItem key={value} value={value}>
                    {t(`scope.${value}`)}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            {scope === 'category' ? (
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  select
                  label={t('category')}
                  value={categoryId}
                  onChange={(event) => setCategoryId(event.target.value)}
                  required
                >
                  {categories.map((category) => (
                    <MenuItem key={category.id} value={category.id}>
                      {category.parent_id
                        ? `${isArabic ? category.parent_name_ar : category.parent_name_en} · `
                        : ''}
                      {isArabic ? category.name_ar : category.name_en}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            ) : null}
            {scope === 'selected' ? (
              <Grid size={{ xs: 12 }}>
                <Autocomplete
                  multiple
                  filterOptions={(options) => options}
                  options={variantOptions}
                  value={selectedVariants}
                  inputValue={variantSearch}
                  onInputChange={(_event, value) => setVariantSearch(value)}
                  onChange={(_event, value) => setSelectedVariants(value)}
                  isOptionEqualToValue={(option, value) => option.variant_id === value.variant_id}
                  getOptionLabel={(option) =>
                    `${isArabic ? option.product_name_ar : option.product_name_en} · ${
                      isArabic ? option.variant_name_ar : option.variant_name_en
                    }${option.sku ? ` · ${option.sku}` : ''}`
                  }
                  loading={variantQuery.isLoading}
                  renderInput={(params) => (
                    <TextField
                      {...params}
                      label={t('selectedProducts')}
                      placeholder={t('productSearchPlaceholder')}
                      required
                    />
                  )}
                />
              </Grid>
            ) : null}
            <Grid size={{ xs: 12 }}>
              <TextField
                label={t('notes')}
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                multiline
                minRows={3}
              />
            </Grid>
          </Grid>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('cancel')}
        </Button>
        <Button
          variant="contained"
          startIcon={<AddTaskRoundedIcon />}
          onClick={submit}
          disabled={!formValid || mutation.isPending || optionsFailed}
        >
          {t(mutation.isPending ? 'creating' : 'createSession')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
