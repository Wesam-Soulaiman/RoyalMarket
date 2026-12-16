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
  type ProductOptionWritePayload,
  type ProductSaleType,
  type ProductUnit,
  type ProductVariantWritePayload,
  type ProductWritePayload,
} from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState, type ChangeEvent } from 'react';
import {
  Controller,
  useFieldArray,
  useForm,
  useWatch,
  type Control,
  type FieldErrors,
  type UseFormRegister,
} from 'react-hook-form';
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
import { productImagesQueryKey } from '@/features/catalog/products/productImages';
import { uploadPendingProductImages } from '@/features/catalog/products/productImageUpload';
import { PendingProductImagesEditor } from '@/features/catalog/products/PendingProductImagesEditor';
import { ProductColorPickerField } from '@/features/catalog/products/ProductColorPickerField';
import { ProductImagesEditor } from '@/features/catalog/products/ProductImagesEditor';

interface ProductFormDialogProps {
  organizationId: string;
  product?: Product;
  onClose: () => void;
}

const unitValues = ['piece', 'box', 'kilogram', 'gram', 'liter'] as const;
const saleTypeValues = ['unit', 'weight'] as const;
const currencyValues = ['USD', 'SYP'] as const;

const emptyOptionValue = (): ProductFormValues['options'][number]['values'][number] => ({
  code: '',
  nameAr: '',
  nameEn: '',
  colorHex: '',
  sortOrder: 0,
  isActive: true,
});

const emptyOption = (): ProductFormValues['options'][number] => ({
  code: '',
  nameAr: '',
  nameEn: '',
  isRequired: true,
  sortOrder: 0,
  isActive: true,
  values: [emptyOptionValue()],
});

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
  optionSelections: {},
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
  const optionValueSchema = z.object({
    id: z.string().optional(),
    code: z
      .string()
      .trim()
      .min(1, t('fieldRequired'))
      .regex(/^[a-z0-9]+(?:[-_][a-z0-9]+)*$/, t('invalidCode')),
    nameAr: z.string().trim().min(1, t('fieldRequired')),
    nameEn: z.string().trim().min(1, t('fieldRequired')),
    colorHex: z
      .string()
      .trim()
      .refine((value) => value === '' || /^#[0-9A-Fa-f]{6}$/.test(value), t('invalidColorHex')),
    sortOrder: z.number().int().min(0, t('invalidSortOrder')),
    isActive: z.boolean(),
  });
  const optionSchema = z.object({
    id: z.string().optional(),
    code: z
      .string()
      .trim()
      .min(1, t('fieldRequired'))
      .regex(/^[a-z0-9]+(?:[-_][a-z0-9]+)*$/, t('invalidCode')),
    nameAr: z.string().trim().min(1, t('fieldRequired')),
    nameEn: z.string().trim().min(1, t('fieldRequired')),
    isRequired: z.boolean(),
    sortOrder: z.number().int().min(0, t('invalidSortOrder')),
    isActive: z.boolean(),
    values: z.array(optionValueSchema).min(1, t('optionValueRequired')),
  });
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
    optionSelections: z.record(z.string(), z.string()),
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
      options: z.array(optionSchema),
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
      const optionCodes = values.options.map((option) => option.code);
      if (new Set(optionCodes).size !== optionCodes.length) {
        context.addIssue({ code: 'custom', path: ['options'], message: t('duplicateOptionCode') });
      }
      values.options.forEach((option, optionIndex) => {
        const valueCodes = option.values.map((value) => value.code);
        if (new Set(valueCodes).size !== valueCodes.length) {
          context.addIssue({
            code: 'custom',
            path: ['options', optionIndex, 'values'],
            message: t('duplicateValueCode'),
          });
        }
        if (
          option.isActive &&
          option.isRequired &&
          !option.values.some((value) => value.isActive)
        ) {
          context.addIssue({
            code: 'custom',
            path: ['options', optionIndex, 'values'],
            message: t('activeOptionValueRequired'),
          });
        }
      });
      values.variants.forEach((variant, index) => {
        if (variant.offerPrice && Number(variant.offerPrice) > Number(variant.salePrice)) {
          context.addIssue({
            code: 'custom',
            path: ['variants', index, 'offerPrice'],
            message: t('offerExceedsPrice'),
          });
        }
        if (variant.isActive) {
          values.options.forEach((option) => {
            if (!option.isActive || !option.isRequired) return;
            const selectedCode = variant.optionSelections[option.code];
            const selectedValue = option.values.find((value) => value.code === selectedCode);
            if (!selectedValue?.isActive) {
              context.addIssue({
                code: 'custom',
                path: ['variants', index, 'optionSelections', option.code],
                message: t('requiredOptionSelection'),
              });
            }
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
  options: Array<{
    id?: string | undefined;
    code: string;
    nameAr: string;
    nameEn: string;
    isRequired: boolean;
    sortOrder: number;
    isActive: boolean;
    values: Array<{
      id?: string | undefined;
      code: string;
      nameAr: string;
      nameEn: string;
      colorHex: string;
      sortOrder: number;
      isActive: boolean;
    }>;
  }>;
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
    optionSelections: Record<string, string>;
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
    options:
      product?.options.map((option) => ({
        id: option.id,
        code: option.code,
        nameAr: option.name_ar,
        nameEn: option.name_en,
        isRequired: option.is_required,
        sortOrder: option.sort_order,
        isActive: option.is_active,
        values: option.values.map((value) => ({
          id: value.id,
          code: value.code,
          nameAr: value.name_ar,
          nameEn: value.name_en,
          colorHex: value.color_hex,
          sortOrder: value.sort_order,
          isActive: value.is_active,
        })),
      })) ?? [],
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
      optionSelections: Object.fromEntries(
        variant.option_selections.map((selection) => [selection.option_code, selection.value_code]),
      ),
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
  const [persistedProduct, setPersistedProduct] = useState<Product | undefined>(product);
  const [pendingImages, setPendingImages] = useState<File[]>([]);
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
  const {
    fields: optionFields,
    append: appendOption,
    remove: removeOption,
  } = useFieldArray({ control, name: 'options' });
  const variants = useWatch({ control, name: 'variants' });
  const options = useWatch({ control, name: 'options' });

  const categoryQuery = useQuery({
    queryKey: [
      ...categoryTreeQueryKey(organizationId),
      { includeInactive: Boolean(persistedProduct) },
    ],
    queryFn: () => catalogApi.getCategoryTree(organizationId, Boolean(persistedProduct)),
    enabled: Boolean(organizationId),
  });
  const brandQuery = useQuery({
    queryKey: [...brandQueryKey(organizationId), { formOptions: true }],
    queryFn: () => catalogApi.getBrands(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId),
  });
  const categories = flattenCategoryTree(categoryQuery.data ?? []).filter(
    ({ category }) => category.is_active || category.id === persistedProduct?.category.id,
  );
  const brands = (brandQuery.data?.results ?? []).filter(
    (brand) => brand.is_active || brand.id === persistedProduct?.brand?.id,
  );

  const mutation = useMutation({
    mutationFn: async (values: ProductFormValues) => {
      const optionPayload: ProductOptionWritePayload[] = values.options.map((option) => ({
        ...(option.id ? { id: option.id } : {}),
        code: option.code.trim(),
        name_ar: option.nameAr.trim(),
        name_en: option.nameEn.trim(),
        is_required: option.isRequired,
        sort_order: option.sortOrder,
        is_active: option.isActive,
        values: option.values.map((value) => ({
          ...(value.id ? { id: value.id } : {}),
          code: value.code.trim(),
          name_ar: value.nameAr.trim(),
          name_en: value.nameEn.trim(),
          color_hex: value.colorHex.trim().toUpperCase(),
          sort_order: value.sortOrder,
          is_active: value.isActive,
        })),
      }));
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
        option_selections: values.options.flatMap((option) => {
          const selectedValue = variant.optionSelections[option.code];
          if (!option.isActive || !selectedValue) return [];
          return [{ option_code: option.code, value_code: selectedValue }];
        }),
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
        options: optionPayload,
        variants: variantPayload,
      };
      const wasCreated = !persistedProduct;
      const savedProduct = persistedProduct
        ? await catalogApi.updateProduct(organizationId, persistedProduct.id, payload)
        : await catalogApi.createProduct(organizationId, payload);
      const imageResult = await uploadPendingProductImages(
        organizationId,
        savedProduct,
        pendingImages,
      );
      return { ...imageResult, wasCreated };
    },
    onSuccess: async (result) => {
      queryClient.setQueryData(
        productImagesQueryKey(organizationId, result.product.id),
        result.product.images,
      );
      await queryClient.invalidateQueries({ queryKey: productQueryKey(organizationId) });
      if (result.failedFiles.length > 0) {
        setPersistedProduct(result.product);
        setPendingImages(result.failedFiles);
        toast.error(
          t('images.partialUploadError', {
            uploaded: result.uploadedCount,
            failed: result.failedFiles.length,
          }),
        );
        return;
      }
      toast.success(t(result.wasCreated ? 'createSuccess' : 'updateSuccess'));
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
      <DialogTitle>{t(persistedProduct ? 'editProduct' : 'addProduct')}</DialogTitle>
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
                <Grid size={{ xs: 12, md: 6 }}>
                  <Controller
                    name="categoryId"
                    control={control}
                    render={({ field }) => (
                      <SearchSelect
                        label={t('category')}
                        value={field.value}
                        options={categories.map(({ category, depth }) => ({
                          value: category.id,
                          label: `${'— '.repeat(depth)}${isArabic ? category.name_ar : category.name_en}${!category.is_active ? ` (${t('hidden')})` : ''}`,
                          keywords: [category.name_ar, category.name_en],
                        }))}
                        onChange={(value) => field.onChange(value ?? '')}
                        onBlur={field.onBlur}
                        name={field.name}
                        inputRef={field.ref}
                        disabled={categoryQuery.isLoading}
                        error={Boolean(errors.categoryId)}
                        helperText={errors.categoryId?.message}
                      />
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 12, md: 6 }}>
                  <Controller
                    name="brandId"
                    control={control}
                    render={({ field }) => (
                      <SearchSelect
                        label={t('brand')}
                        value={field.value}
                        options={[
                          { value: '', label: t('withoutBrand') },
                          ...brands.map((brand) => ({
                            value: brand.id,
                            label: `${isArabic ? brand.name_ar : brand.name_en}${!brand.is_active ? ` (${t('hidden')})` : ''}`,
                            keywords: [brand.name_ar, brand.name_en],
                          })),
                        ]}
                        onChange={(value) => field.onChange(value ?? '')}
                        onBlur={field.onBlur}
                        name={field.name}
                        inputRef={field.ref}
                        disabled={brandQuery.isLoading}
                        error={Boolean(errors.brandId)}
                        helperText={errors.brandId?.message}
                      />
                    )}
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
                <Grid size={{ xs: 12, md: 6 }}>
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
            {persistedProduct && pendingImages.length === 0 ? (
              <ProductImagesEditor organizationId={organizationId} product={persistedProduct} />
            ) : (
              <PendingProductImagesEditor
                files={pendingImages}
                onChange={setPendingImages}
                disabled={mutation.isPending}
                retryMode={Boolean(persistedProduct)}
              />
            )}

            <Divider />
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
              >
                <Box>
                  <Typography variant="h6">{t('optionsTitle')}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {t('optionsDescription')}
                  </Typography>
                </Box>
                <Button
                  startIcon={<AddRoundedIcon />}
                  variant="outlined"
                  onClick={() => appendOption(emptyOption())}
                >
                  {t('addOption')}
                </Button>
              </Stack>
              {typeof errors.options?.message === 'string' ? (
                <Alert severity="error">{errors.options.message}</Alert>
              ) : null}
              {optionFields.length === 0 ? (
                <Alert severity="info">{t('optionsEmptyHint')}</Alert>
              ) : null}
              {optionFields.map((field, optionIndex) => (
                <ProductOptionEditor
                  key={field.id}
                  control={control}
                  register={register}
                  errors={errors}
                  optionIndex={optionIndex}
                  option={options[optionIndex] ?? emptyOption()}
                  onRemove={() => removeOption(optionIndex)}
                />
              ))}
            </Stack>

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
                        {options
                          .filter((option) => option.isActive && option.code)
                          .map((option) => {
                            const selectedCode =
                              variants[index]?.optionSelections[option.code] ?? '';
                            const availableValues = option.values.filter(
                              (value) => value.isActive || value.code === selectedCode,
                            );
                            return (
                              <Grid key={option.id ?? option.code} size={{ xs: 12, md: 6 }}>
                                <Controller
                                  name={`variants.${index}.optionSelections.${option.code}`}
                                  control={control}
                                  render={({ field: input }) => (
                                    <SearchSelect
                                      value={input.value ?? ''}
                                      label={`${isArabic ? option.nameAr : option.nameEn}${
                                        option.isRequired ? ' *' : ''
                                      }`}
                                      options={[
                                        ...(!option.isRequired
                                          ? [{ value: '', label: t('noOptionSelection') }]
                                          : []),
                                        ...availableValues.map((value) => ({
                                          value: value.code,
                                          label: isArabic ? value.nameAr : value.nameEn,
                                          keywords: [value.nameAr, value.nameEn, value.code],
                                        })),
                                      ]}
                                      onChange={(value) => input.onChange(value ?? '')}
                                      onBlur={input.onBlur}
                                      name={input.name}
                                      inputRef={input.ref}
                                      error={Boolean(
                                        variantErrors?.optionSelections?.[option.code],
                                      )}
                                      helperText={
                                        variantErrors?.optionSelections?.[option.code]?.message
                                      }
                                    />
                                  )}
                                />
                              </Grid>
                            );
                          })}
                        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                          <Controller
                            name={`variants.${index}.unit`}
                            control={control}
                            render={({ field: input }) => (
                              <SearchSelect
                                label={t('unit')}
                                value={input.value}
                                options={unitValues.map((unit) => ({
                                  value: unit,
                                  label: t(`units.${unit}`),
                                }))}
                                onChange={input.onChange}
                                onBlur={input.onBlur}
                                name={input.name}
                                inputRef={input.ref}
                              />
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
                              <SearchSelect
                                label={t('saleType')}
                                value={input.value}
                                options={saleTypeValues.map((saleType) => ({
                                  value: saleType,
                                  label: t(`saleTypes.${saleType}`),
                                }))}
                                onChange={input.onChange}
                                onBlur={input.onBlur}
                                name={input.name}
                                inputRef={input.ref}
                              />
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
                              <SearchSelect
                                label={t('saleCurrency')}
                                value={input.value}
                                options={currencyValues.map((currency) => ({
                                  value: currency,
                                  label: t(`currencies.${currency}`),
                                }))}
                                onChange={input.onChange}
                                onBlur={input.onBlur}
                                name={input.name}
                                inputRef={input.ref}
                              />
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

interface ProductOptionEditorProps {
  control: Control<ProductFormValues>;
  register: UseFormRegister<ProductFormValues>;
  errors: FieldErrors<ProductFormValues>;
  optionIndex: number;
  option: ProductFormValues['options'][number];
  onRemove: () => void;
}

function ProductOptionEditor({
  control,
  register,
  errors,
  optionIndex,
  option,
  onRemove,
}: ProductOptionEditorProps) {
  const { t } = useTranslation('products');
  const optionErrors = errors.options?.[optionIndex];
  const { fields, append, remove } = useFieldArray({
    control,
    name: `options.${optionIndex}.values`,
  });

  return (
    <Paper variant="outlined" sx={{ p: { xs: 1.5, md: 2 } }}>
      <Stack spacing={2}>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
          <Chip label={t('optionNumber', { number: optionIndex + 1 })} color="secondary" />
          {!option.isActive ? <Chip label={t('hidden')} size="small" /> : null}
          <Box sx={{ flex: 1 }} />
          <Tooltip title={option.id ? t('hideExistingOptionHint') : t('removeOption')}>
            <span>
              <IconButton color="error" disabled={Boolean(option.id)} onClick={onRemove}>
                <DeleteOutlineRoundedIcon />
              </IconButton>
            </span>
          </Tooltip>
        </Stack>

        <Grid container spacing={1.75}>
          <Grid size={{ xs: 12, md: 4 }}>
            <TextField
              label={t('optionNameAr')}
              dir="rtl"
              error={Boolean(optionErrors?.nameAr)}
              helperText={optionErrors?.nameAr?.message}
              {...register(`options.${optionIndex}.nameAr`)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <TextField
              label={t('optionNameEn')}
              dir="ltr"
              error={Boolean(optionErrors?.nameEn)}
              helperText={optionErrors?.nameEn?.message}
              {...register(`options.${optionIndex}.nameEn`)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <TextField
              label={t('optionCode')}
              dir="ltr"
              slotProps={{ htmlInput: { readOnly: Boolean(option.id) } }}
              error={Boolean(optionErrors?.code)}
              helperText={optionErrors?.code?.message ?? t('optionCodeHint')}
              {...register(`options.${optionIndex}.code`)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <TextField
              type="number"
              label={t('optionSortOrder')}
              slotProps={{ htmlInput: { min: 0 } }}
              error={Boolean(optionErrors?.sortOrder)}
              helperText={optionErrors?.sortOrder?.message}
              {...register(`options.${optionIndex}.sortOrder`, { valueAsNumber: true })}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 8 }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
              <Controller
                name={`options.${optionIndex}.isRequired`}
                control={control}
                render={({ field }) => (
                  <FormControlLabel
                    control={
                      <Switch
                        checked={field.value}
                        onChange={(_event, checked) => field.onChange(checked)}
                      />
                    }
                    label={t('optionRequired')}
                  />
                )}
              />
              <Controller
                name={`options.${optionIndex}.isActive`}
                control={control}
                render={({ field }) => (
                  <FormControlLabel
                    control={
                      <Switch
                        checked={field.value}
                        onChange={(_event, checked) => field.onChange(checked)}
                      />
                    }
                    label={t('optionActive')}
                  />
                )}
              />
            </Stack>
          </Grid>
        </Grid>

        <Divider />
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1}
          sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
        >
          <Typography variant="subtitle1">{t('optionValuesTitle')}</Typography>
          <Button
            size="small"
            startIcon={<AddRoundedIcon />}
            onClick={() => append(emptyOptionValue())}
          >
            {t('addOptionValue')}
          </Button>
        </Stack>
        {typeof optionErrors?.values?.message === 'string' ? (
          <Alert severity="error">{optionErrors.values.message}</Alert>
        ) : null}

        <Stack spacing={1.25}>
          {fields.map((field, valueIndex) => {
            const value = option.values[valueIndex] ?? emptyOptionValue();
            const valueErrors = optionErrors?.values?.[valueIndex];
            return (
              <Paper key={field.id} variant="outlined" sx={{ p: 1.5, bgcolor: 'action.hover' }}>
                <Grid container spacing={1.25} sx={{ alignItems: 'flex-start' }}>
                  <Grid size={{ xs: 12, md: 3 }}>
                    <TextField
                      label={t('optionValueNameAr')}
                      dir="rtl"
                      error={Boolean(valueErrors?.nameAr)}
                      helperText={valueErrors?.nameAr?.message}
                      {...register(`options.${optionIndex}.values.${valueIndex}.nameAr`)}
                    />
                  </Grid>
                  <Grid size={{ xs: 12, md: 3 }}>
                    <TextField
                      label={t('optionValueNameEn')}
                      dir="ltr"
                      error={Boolean(valueErrors?.nameEn)}
                      helperText={valueErrors?.nameEn?.message}
                      {...register(`options.${optionIndex}.values.${valueIndex}.nameEn`)}
                    />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 6, md: 2 }}>
                    <TextField
                      label={t('optionValueCode')}
                      dir="ltr"
                      slotProps={{ htmlInput: { readOnly: Boolean(value.id) } }}
                      error={Boolean(valueErrors?.code)}
                      helperText={valueErrors?.code?.message}
                      {...register(`options.${optionIndex}.values.${valueIndex}.code`)}
                    />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 6, md: 2 }}>
                    <Controller
                      name={`options.${optionIndex}.values.${valueIndex}.colorHex`}
                      control={control}
                      render={({ field: input }) => (
                        <ProductColorPickerField
                          name={input.name}
                          label={t('colorHex')}
                          value={input.value}
                          onChange={input.onChange}
                          onBlur={input.onBlur}
                          error={Boolean(valueErrors?.colorHex)}
                          helperText={valueErrors?.colorHex?.message ?? t('optional')}
                        />
                      )}
                    />
                  </Grid>
                  <Grid
                    size={{ xs: 8, md: 1 }}
                    sx={{ display: 'flex', minHeight: 56, alignItems: 'center' }}
                  >
                    <Controller
                      name={`options.${optionIndex}.values.${valueIndex}.isActive`}
                      control={control}
                      render={({ field: input }) => (
                        <Tooltip title={t('optionValueActive')}>
                          <Switch
                            checked={input.value}
                            onChange={(_event, checked) => input.onChange(checked)}
                          />
                        </Tooltip>
                      )}
                    />
                  </Grid>
                  <Grid
                    size={{ xs: 4, md: 1 }}
                    sx={{
                      display: 'flex',
                      minHeight: 56,
                      alignItems: 'center',
                      justifyContent: 'flex-end',
                    }}
                  >
                    <Tooltip title={value.id ? t('hideExistingValueHint') : t('removeOptionValue')}>
                      <span>
                        <IconButton
                          color="error"
                          disabled={fields.length === 1 || Boolean(value.id)}
                          onClick={() => remove(valueIndex)}
                        >
                          <DeleteOutlineRoundedIcon fontSize="small" />
                        </IconButton>
                      </span>
                    </Tooltip>
                  </Grid>
                  <Grid size={{ xs: 12, md: 3 }}>
                    <TextField
                      type="number"
                      label={t('optionValueSortOrder')}
                      slotProps={{ htmlInput: { min: 0 } }}
                      error={Boolean(valueErrors?.sortOrder)}
                      helperText={valueErrors?.sortOrder?.message}
                      {...register(`options.${optionIndex}.values.${valueIndex}.sortOrder`, {
                        valueAsNumber: true,
                      })}
                    />
                  </Grid>
                </Grid>
              </Paper>
            );
          })}
        </Stack>
      </Stack>
    </Paper>
  );
}
