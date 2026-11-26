import AddRoundedIcon from '@mui/icons-material/AddRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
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
  FormControlLabel,
  Grid,
  IconButton,
  MenuItem,
  Paper,
  Radio,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { zodResolver } from '@hookform/resolvers/zod';
import {
  catalogApi,
  normalizeApiError,
  type Product,
  type ProductCurrency,
  type ProductSaleType,
  type ProductUnit,
  type ProductVariantWritePayload,
  type ProductWritePayload,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState, type ChangeEvent } from 'react';
import { Controller, useFieldArray, useForm, useWatch } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';
import { z } from 'zod';

import { brandQueryKey } from '@/features/catalog/brands/brandList';
import { slugifyCatalogName } from '@/features/catalog/catalogUtils';
import {
  categoryTreeQueryKey,
  flattenCategoryTree,
} from '@/features/catalog/categories/categoryTree';
import { productQueryKey } from '@/features/catalog/products/productList';

interface ProductFormDialogProps {
  organizationId: string;
  product?: Product;
  onClose: () => void;
}

const unitValues = ['piece', 'box', 'kilogram', 'gram', 'liter'] as const;
const saleTypeValues = ['unit', 'weight'] as const;
const currencyValues = ['USD', 'SYP'] as const;

const emptyVariant = (isDefault = false): ProductFormValues['variants'][number] => ({
  nameAr: '',
  nameEn: '',
  sku: '',
  barcode: '',
  unit: 'piece',
  unitValue: '1',
  saleType: 'unit',
  salePrice: '',
  saleCurrency: 'SYP',
  offerPrice: '',
  purchaseCostUsd: '0',
  sortOrder: 0,
  isDefault,
  isActive: true,
});

const decimalPattern = /^\d+(?:\.\d+)?$/;

function positiveDecimal(message: string) {
  return z
    .string()
    .trim()
    .regex(decimalPattern, message)
    .refine((value) => Number(value) > 0, message);
}

function nonNegativeDecimal(message: string) {
  return z
    .string()
    .trim()
    .regex(decimalPattern, message)
    .refine((value) => Number(value) >= 0, message);
}

function buildSchema(t: (key: string) => string) {
  const variantSchema = z.object({
    id: z.string().optional(),
    nameAr: z.string().trim().min(1, t('fieldRequired')),
    nameEn: z.string().trim().min(1, t('fieldRequired')),
    sku: z.string(),
    barcode: z.string(),
    unit: z.enum(unitValues),
    unitValue: positiveDecimal(t('invalidPositiveNumber')),
    saleType: z.enum(saleTypeValues),
    salePrice: positiveDecimal(t('invalidPositiveNumber')),
    saleCurrency: z.enum(currencyValues),
    offerPrice: z
      .string()
      .trim()
      .refine(
        (value) => value === '' || (decimalPattern.test(value) && Number(value) > 0),
        t('invalidPositiveNumber'),
      ),
    purchaseCostUsd: nonNegativeDecimal(t('invalidNonNegativeNumber')),
    sortOrder: z.number().int().min(0, t('invalidSortOrder')),
    isDefault: z.boolean(),
    isActive: z.boolean(),
  });

  return z
    .object({
      categoryId: z.string().min(1, t('fieldRequired')),
      brandId: z.string(),
      nameAr: z.string().trim().min(1, t('fieldRequired')),
      nameEn: z.string().trim().min(1, t('fieldRequired')),
      slug: z
        .string()
        .trim()
        .min(1, t('fieldRequired'))
        .regex(/^[a-z0-9]+(?:[-_][a-z0-9]+)*$/, t('invalidSlug')),
      descriptionAr: z.string(),
      descriptionEn: z.string(),
      sortOrder: z.number().int().min(0, t('invalidSortOrder')),
      variants: z.array(variantSchema).min(1, t('variantRequired')),
    })
    .superRefine((values, context) => {
      const activeVariants = values.variants.filter((variant) => variant.isActive);
      const defaultVariants = values.variants.filter((variant) => variant.isDefault);
      if (activeVariants.length === 0) {
        context.addIssue({
          code: 'custom',
          path: ['variants'],
          message: t('activeVariantRequired'),
        });
      }
      if (defaultVariants.length !== 1) {
        context.addIssue({ code: 'custom', path: ['variants'], message: t('defaultRequired') });
      } else if (!defaultVariants[0]?.isActive) {
        context.addIssue({ code: 'custom', path: ['variants'], message: t('defaultMustBeActive') });
      }
      values.variants.forEach((variant, index) => {
        if (variant.offerPrice && Number(variant.offerPrice) > Number(variant.salePrice)) {
          context.addIssue({
            code: 'custom',
            path: ['variants', index, 'offerPrice'],
            message: t('offerExceedsPrice'),
          });
        }
      });
    });
}

type ProductFormValues = {
  categoryId: string;
  brandId: string;
  nameAr: string;
  nameEn: string;
  slug: string;
  descriptionAr: string;
  descriptionEn: string;
  sortOrder: number;
  variants: Array<{
    id?: string | undefined;
    nameAr: string;
    nameEn: string;
    sku: string;
    barcode: string;
    unit: ProductUnit;
    unitValue: string;
    saleType: ProductSaleType;
    salePrice: string;
    saleCurrency: ProductCurrency;
    offerPrice: string;
    purchaseCostUsd: string;
    sortOrder: number;
    isDefault: boolean;
    isActive: boolean;
  }>;
};

function initialValues(product?: Product): ProductFormValues {
  return {
    categoryId: product?.category.id ?? '',
    brandId: product?.brand?.id ?? '',
    nameAr: product?.name_ar ?? '',
    nameEn: product?.name_en ?? '',
    slug: product?.slug ?? '',
    descriptionAr: product?.description_ar ?? '',
    descriptionEn: product?.description_en ?? '',
    sortOrder: product?.sort_order ?? 0,
    variants: product?.variants.map((variant) => ({
      id: variant.id,
      nameAr: variant.name_ar,
      nameEn: variant.name_en,
      sku: variant.sku,
      barcode: variant.barcode,
      unit: variant.unit,
      unitValue: variant.unit_value,
      saleType: variant.sale_type,
      salePrice: variant.sale_price,
      saleCurrency: variant.sale_currency,
      offerPrice: variant.offer_price ?? '',
      purchaseCostUsd: variant.purchase_cost_usd,
      sortOrder: variant.sort_order,
      isDefault: variant.is_default,
      isActive: variant.is_active,
    })) ?? [emptyVariant(true)],
  };
}

export default function ProductFormDialog({
  organizationId,
  product,
  onClose,
}: ProductFormDialogProps) {
  const { t, i18n } = useTranslation('products');
  const queryClient = useQueryClient();
  const [isSlugAutomatic, setIsSlugAutomatic] = useState(!product);
  const isArabic = i18n.resolvedLanguage !== 'en';
  const schema = useMemo(() => buildSchema(t), [t]);
  const {
    control,
    register,
    handleSubmit,
    setError,
    setValue,
    formState: { errors },
  } = useForm<ProductFormValues>({
    resolver: zodResolver(schema),
    defaultValues: initialValues(product),
  });
  const { fields, append, remove } = useFieldArray({ control, name: 'variants' });
  const variants = useWatch({ control, name: 'variants' });

  const categoryQuery = useQuery({
    queryKey: [...categoryTreeQueryKey(organizationId), { includeInactive: Boolean(product) }],
    queryFn: () => catalogApi.getCategoryTree(organizationId, Boolean(product)),
    enabled: Boolean(organizationId),
  });
  const brandQuery = useQuery({
    queryKey: [...brandQueryKey(organizationId), { formOptions: true }],
    queryFn: () => catalogApi.getBrands(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId),
  });
  const categories = flattenCategoryTree(categoryQuery.data ?? []).filter(
    ({ category }) => category.is_active || category.id === product?.category.id,
  );
  const brands = (brandQuery.data?.results ?? []).filter(
    (brand) => brand.is_active || brand.id === product?.brand?.id,
  );

  const mutation = useMutation({
    mutationFn: (values: ProductFormValues) => {
      const variantPayload: ProductVariantWritePayload[] = values.variants.map((variant) => ({
        ...(variant.id ? { id: variant.id } : {}),
        name_ar: variant.nameAr.trim(),
        name_en: variant.nameEn.trim(),
        sku: variant.sku.trim(),
        barcode: variant.barcode.trim(),
        unit: variant.unit,
        unit_value: variant.unitValue.trim(),
        sale_type: variant.saleType,
        sale_price: variant.salePrice.trim(),
        sale_currency: variant.saleCurrency,
        offer_price: variant.offerPrice.trim() || null,
        purchase_cost_usd: variant.purchaseCostUsd.trim(),
        sort_order: variant.sortOrder,
        is_default: variant.isDefault,
        is_active: variant.isActive,
      }));
      const payload: ProductWritePayload = {
        category_id: values.categoryId,
        brand_id: values.brandId || null,
        name_ar: values.nameAr.trim(),
        name_en: values.nameEn.trim(),
        slug: values.slug.trim(),
        description_ar: values.descriptionAr.trim(),
        description_en: values.descriptionEn.trim(),
        sort_order: values.sortOrder,
        variants: variantPayload,
      };
      return product
        ? catalogApi.updateProduct(organizationId, product.id, payload)
        : catalogApi.createProduct(organizationId, payload);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: productQueryKey(organizationId) });
      toast.success(t(product ? 'updateSuccess' : 'createSuccess'));
      onClose();
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      const simpleFieldMap = {
        category_id: 'categoryId',
        brand_id: 'brandId',
        name_ar: 'nameAr',
        name_en: 'nameEn',
        slug: 'slug',
        description_ar: 'descriptionAr',
        description_en: 'descriptionEn',
        sort_order: 'sortOrder',
      } as const;
      let mapped = false;
      for (const [apiField, messages] of Object.entries(details.fields)) {
        const formField = simpleFieldMap[apiField as keyof typeof simpleFieldMap];
        if (!formField || !messages[0]) continue;
        setError(formField, { type: 'server', message: messages[0] });
        mapped = true;
      }
      if (!mapped) toast.error(details.message || t('saveError'));
    },
  });

  const chooseDefault = (selectedIndex: number) => {
    variants.forEach((_variant, index) => {
      setValue(`variants.${index}.isDefault`, index === selectedIndex, { shouldValidate: true });
    });
    setValue(`variants.${selectedIndex}.isActive`, true, { shouldValidate: true });
  };
  const removeVariant = (index: number) => {
    const removedWasDefault = variants[index]?.isDefault;
    remove(index);
    if (removedWasDefault && fields.length > 1) {
      const nextIndex = index === 0 ? 0 : index - 1;
      setValue(`variants.${nextIndex}.isDefault`, true, { shouldValidate: true });
      setValue(`variants.${nextIndex}.isActive`, true, { shouldValidate: true });
    }
  };
  const submit = handleSubmit((values) => mutation.mutate(values));

  return (
    <Dialog open fullWidth maxWidth="lg" onClose={mutation.isPending ? undefined : onClose}>
      <DialogTitle>{t(product ? 'editProduct' : 'addProduct')}</DialogTitle>
      <form onSubmit={(event) => void submit(event)} noValidate>
        <DialogContent dividers>
          <Stack spacing={3}>
            {mutation.isError ? <Alert severity="error">{t('saveError')}</Alert> : null}
            <Box>
              <Typography variant="h6" sx={{ mb: 2 }}>
                {t('basicInformation')}
              </Typography>
              <Grid container spacing={2}>
                <Grid size={{ xs: 12, md: 6 }}>
                  <TextField
                    label={t('nameAr')}
                    dir="rtl"
                    autoFocus
                    error={Boolean(errors.nameAr)}
                    helperText={errors.nameAr?.message}
                    {...register('nameAr')}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 6 }}>
                  <TextField
                    label={t('nameEn')}
                    dir="ltr"
                    error={Boolean(errors.nameEn)}
                    helperText={errors.nameEn?.message}
                    {...register('nameEn', {
                      onChange: (event: ChangeEvent<HTMLInputElement>) => {
                        if (isSlugAutomatic) {
                          setValue('slug', slugifyCatalogName(event.target.value), {
                            shouldValidate: true,
                          });
                        }
                      },
                    })}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 5 }}>
                  <Controller
                    name="categoryId"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        select
                        label={t('category')}
                        disabled={categoryQuery.isLoading}
                        error={Boolean(errors.categoryId)}
                        helperText={errors.categoryId?.message}
                      >
                        {categories.map(({ category, depth }) => (
                          <MenuItem key={category.id} value={category.id}>
                            {'— '.repeat(depth)}
                            {isArabic ? category.name_ar : category.name_en}
                            {!category.is_active ? ` (${t('hidden')})` : ''}
                          </MenuItem>
                        ))}
                      </TextField>
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 4 }}>
                  <Controller
                    name="brandId"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        select
                        label={t('brand')}
                        disabled={brandQuery.isLoading}
                        error={Boolean(errors.brandId)}
                        helperText={errors.brandId?.message}
                      >
                        <MenuItem value="">{t('withoutBrand')}</MenuItem>
                        {brands.map((brand) => (
                          <MenuItem key={brand.id} value={brand.id}>
                            {isArabic ? brand.name_ar : brand.name_en}
                            {!brand.is_active ? ` (${t('hidden')})` : ''}
                          </MenuItem>
                        ))}
                      </TextField>
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 3 }}>
                  <TextField
                    type="number"
                    label={t('sortOrder')}
                    error={Boolean(errors.sortOrder)}
                    helperText={errors.sortOrder?.message}
                    slotProps={{ htmlInput: { min: 0 } }}
                    {...register('sortOrder', { valueAsNumber: true })}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 6 }}>
                  <TextField
                    label={t('slug')}
                    dir="ltr"
                    error={Boolean(errors.slug)}
                    helperText={errors.slug?.message ?? t('slugHint')}
                    {...register('slug', { onChange: () => setIsSlugAutomatic(false) })}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 6 }} />
                <Grid size={{ xs: 12, md: 6 }}>
                  <TextField
                    label={t('descriptionAr')}
                    dir="rtl"
                    multiline
                    minRows={3}
                    {...register('descriptionAr')}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 6 }}>
                  <TextField
                    label={t('descriptionEn')}
                    dir="ltr"
                    multiline
                    minRows={3}
                    {...register('descriptionEn')}
                  />
                </Grid>
              </Grid>
            </Box>

            <Divider />
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
              >
                <Box>
                  <Typography variant="h6">{t('variantsTitle')}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {t('variantsDescription')}
                  </Typography>
                </Box>
                <Button
                  startIcon={<AddRoundedIcon />}
                  variant="outlined"
                  onClick={() => append(emptyVariant(false))}
                >
                  {t('addVariant')}
                </Button>
              </Stack>
              {typeof errors.variants?.message === 'string' ? (
                <Alert severity="error">{errors.variants.message}</Alert>
              ) : null}

              {fields.map((field, index) => {
                const variantErrors = errors.variants?.[index];
                const isDefault = variants[index]?.isDefault ?? false;
                return (
                  <Paper key={field.id} variant="outlined" sx={{ p: { xs: 1.5, md: 2 } }}>
                    <Stack spacing={2}>
                      <Stack direction="row" sx={{ alignItems: 'center', gap: 1 }}>
                        <Chip label={t('variantNumber', { number: index + 1 })} color="primary" />
                        {isDefault ? <Chip label={t('defaultVariant')} color="success" /> : null}
                        <Box sx={{ flex: 1 }} />
                        <Tooltip title={t('removeVariant')}>
                          <span>
                            <IconButton
                              color="error"
                              disabled={fields.length === 1}
                              onClick={() => removeVariant(index)}
                            >
                              <DeleteOutlineRoundedIcon />
                            </IconButton>
                          </span>
                        </Tooltip>
                      </Stack>
                      <Grid container spacing={1.75}>
                        <Grid size={{ xs: 12, md: 6 }}>
                          <TextField
                            label={t('variantNameAr')}
                            dir="rtl"
                            error={Boolean(variantErrors?.nameAr)}
                            helperText={variantErrors?.nameAr?.message}
                            {...register(`variants.${index}.nameAr`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, md: 6 }}>
                          <TextField
                            label={t('variantNameEn')}
                            dir="ltr"
                            error={Boolean(variantErrors?.nameEn)}
                            helperText={variantErrors?.nameEn?.message}
                            {...register(`variants.${index}.nameEn`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, md: 6 }}>
                          <TextField
                            label={t('sku')}
                            dir="ltr"
                            {...register(`variants.${index}.sku`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, md: 6 }}>
                          <TextField
                            label={t('barcode')}
                            dir="ltr"
                            {...register(`variants.${index}.barcode`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <Controller
                            name={`variants.${index}.unit`}
                            control={control}
                            render={({ field: input }) => (
                              <TextField {...input} select label={t('unit')}>
                                {unitValues.map((unit) => (
                                  <MenuItem key={unit} value={unit}>
                                    {t(`units.${unit}`)}
                                  </MenuItem>
                                ))}
                              </TextField>
                            )}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <TextField
                            label={t('unitValue')}
                            dir="ltr"
                            error={Boolean(variantErrors?.unitValue)}
                            helperText={variantErrors?.unitValue?.message}
                            {...register(`variants.${index}.unitValue`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <Controller
                            name={`variants.${index}.saleType`}
                            control={control}
                            render={({ field: input }) => (
                              <TextField {...input} select label={t('saleType')}>
                                {saleTypeValues.map((saleType) => (
                                  <MenuItem key={saleType} value={saleType}>
                                    {t(`saleTypes.${saleType}`)}
                                  </MenuItem>
                                ))}
                              </TextField>
                            )}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <TextField
                            type="number"
                            label={t('variantSortOrder')}
                            slotProps={{ htmlInput: { min: 0 } }}
                            error={Boolean(variantErrors?.sortOrder)}
                            helperText={variantErrors?.sortOrder?.message}
                            {...register(`variants.${index}.sortOrder`, { valueAsNumber: true })}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <TextField
                            label={t('salePrice')}
                            dir="ltr"
                            error={Boolean(variantErrors?.salePrice)}
                            helperText={variantErrors?.salePrice?.message}
                            {...register(`variants.${index}.salePrice`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <Controller
                            name={`variants.${index}.saleCurrency`}
                            control={control}
                            render={({ field: input }) => (
                              <TextField {...input} select label={t('saleCurrency')}>
                                {currencyValues.map((currency) => (
                                  <MenuItem key={currency} value={currency}>
                                    {t(`currencies.${currency}`)}
                                  </MenuItem>
                                ))}
                              </TextField>
                            )}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <TextField
                            label={t('offerPrice')}
                            dir="ltr"
                            error={Boolean(variantErrors?.offerPrice)}
                            helperText={variantErrors?.offerPrice?.message ?? t('optional')}
                            {...register(`variants.${index}.offerPrice`)}
                          />
                        </Grid>
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <TextField
                            label={t('purchaseCostUsd')}
                            dir="ltr"
                            error={Boolean(variantErrors?.purchaseCostUsd)}
                            helperText={variantErrors?.purchaseCostUsd?.message}
                            {...register(`variants.${index}.purchaseCostUsd`)}
                          />
                        </Grid>
                      </Grid>
                      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                        <FormControlLabel
                          control={
                            <Radio checked={isDefault} onChange={() => chooseDefault(index)} />
                          }
                          label={t('setAsDefault')}
                        />
                        <Controller
                          name={`variants.${index}.isActive`}
                          control={control}
                          render={({ field: input }) => (
                            <FormControlLabel
                              control={
                                <Switch
                                  checked={input.value}
                                  onChange={(_event, checked) => input.onChange(checked)}
                                  disabled={isDefault}
                                />
                              }
                              label={t('variantActive')}
                            />
                          )}
                        />
                      </Stack>
                    </Stack>
                  </Paper>
                );
              })}
            </Stack>
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
            {t('cancel')}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={mutation.isPending || categoryQuery.isLoading || brandQuery.isLoading}
          >
            {t(mutation.isPending ? 'saving' : 'save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
