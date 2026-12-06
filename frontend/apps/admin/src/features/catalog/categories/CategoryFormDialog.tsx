import {
  catalogApi,
  normalizeApiError,
  type CategoryTreeNode,
  type CategoryWritePayload,
} from '@royalmarket/api-client';
import { zodResolver } from '@hookform/resolvers/zod';
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Grid,
  TextField,
} from '@mui/material';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';
import { z } from 'zod';

import {
  categoryTreeQueryKey,
  flattenCategoryTree,
  getUnavailableParentIds,
} from '@/features/catalog/categories/categoryTree';
import { slugifyCatalogName } from '@/features/catalog/catalogUtils';

interface CategoryFormDialogProps {
  organizationId: string;
  category?: CategoryTreeNode;
  initialParentId?: string | null;
  tree: CategoryTreeNode[];
  onClose: () => void;
}

const apiFieldMap = {
  parent_id: 'parentId',
  name_ar: 'nameAr',
  name_en: 'nameEn',
  slug: 'slug',
  description_ar: 'descriptionAr',
  description_en: 'descriptionEn',
  sort_order: 'sortOrder',
} as const;

export default function CategoryFormDialog({
  organizationId,
  category,
  initialParentId = null,
  tree,
  onClose,
}: CategoryFormDialogProps) {
  const { t, i18n } = useTranslation('catalog');
  const queryClient = useQueryClient();
  const [isSlugAutomatic, setIsSlugAutomatic] = useState(!category);
  const schema = useMemo(
    () =>
      z.object({
        parentId: z.string(),
        nameAr: z.string().trim().min(1, t('fieldRequired')),
        nameEn: z.string().trim().min(1, t('fieldRequired')),
        slug: z
          .string()
          .trim()
          .min(1, t('fieldRequired'))
          .regex(/^[a-z0-9]+(?:[-_][a-z0-9]+)*$/, t('invalidSlug')),
        descriptionAr: z.string(),
        descriptionEn: z.string(),
        sortOrder: z.number().int(t('invalidSortOrder')).min(0, t('invalidSortOrder')),
      }),
    [t],
  );
  type CategoryFormValues = z.infer<typeof schema>;

  const {
    register,
    control,
    handleSubmit,
    setError,
    setValue,
    formState: { errors },
  } = useForm<CategoryFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      parentId: category?.parent_id ?? initialParentId ?? '',
      nameAr: category?.name_ar ?? '',
      nameEn: category?.name_en ?? '',
      slug: category?.slug ?? '',
      descriptionAr: category?.description_ar ?? '',
      descriptionEn: category?.description_en ?? '',
      sortOrder: category?.sort_order ?? 0,
    },
  });

  const unavailableParentIds = useMemo(
    () => (category ? getUnavailableParentIds(category.id, tree) : new Set<string>()),
    [category, tree],
  );
  const parentOptions = useMemo(
    () =>
      flattenCategoryTree(tree).filter(
        ({ category: option }) =>
          (option.is_active || option.id === category?.parent_id) &&
          !unavailableParentIds.has(option.id),
      ),
    [category?.parent_id, tree, unavailableParentIds],
  );

  const mutation = useMutation({
    mutationFn: async (values: CategoryFormValues) => {
      const parentId = values.parentId || null;
      const payload: CategoryWritePayload = {
        parent_id: parentId,
        name_ar: values.nameAr.trim(),
        name_en: values.nameEn.trim(),
        slug: values.slug.trim(),
        description_ar: values.descriptionAr.trim(),
        description_en: values.descriptionEn.trim(),
        sort_order: values.sortOrder,
      };

      if (!category) return catalogApi.createCategory(organizationId, payload);

      if (parentId === category.parent_id) delete payload.parent_id;
      return catalogApi.updateCategory(organizationId, category.id, payload);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: categoryTreeQueryKey(organizationId) });
      toast.success(t(category ? 'updateSuccess' : 'createSuccess'));
      onClose();
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      let hasFieldError = false;

      for (const [apiField, messages] of Object.entries(details.fields)) {
        const formField = apiFieldMap[apiField as keyof typeof apiFieldMap];
        if (!formField || !messages[0]) continue;
        setError(formField, { type: 'server', message: messages[0] });
        hasFieldError = true;
      }

      if (!hasFieldError) {
        toast.error(details.status === 409 ? t('duplicateError') : t('saveError'));
      }
    },
  });

  const submit = handleSubmit((values) => mutation.mutate(values));
  const isArabic = i18n.resolvedLanguage !== 'en';

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="md">
      <DialogTitle>{t(category ? 'editCategory' : 'addCategory')}</DialogTitle>
      <form onSubmit={(event) => void submit(event)} noValidate>
        <DialogContent dividers>
          <Grid container spacing={2.25}>
            {mutation.isError &&
            Object.keys(normalizeApiError(mutation.error).fields).length === 0 ? (
              <Grid size={12}>
                <Alert severity="error">{t('saveError')}</Alert>
              </Grid>
            ) : null}

            <Grid size={12}>
              <Controller
                name="parentId"
                control={control}
                render={({ field }) => (
                  <SearchSelect
                    label={t('parent')}
                    error={Boolean(errors.parentId)}
                    helperText={errors.parentId?.message}
                    value={field.value ?? ''}
                    options={[
                      { value: '', label: t('rootCategory') },
                      ...parentOptions.map(({ category: option, depth }) => ({
                        value: option.id,
                        label: `${'— '.repeat(depth)}${isArabic ? option.name_ar : option.name_en}${!option.is_active ? ` (${t('hidden')})` : ''}`,
                        keywords: [option.name_ar, option.name_en],
                      })),
                    ]}
                    onChange={(value) => field.onChange(value ?? '')}
                    onBlur={field.onBlur}
                    name={field.name}
                    inputRef={field.ref}
                  />
                )}
              />
            </Grid>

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
                  onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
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
              <TextField
                label={t('slug')}
                dir="ltr"
                error={Boolean(errors.slug)}
                helperText={errors.slug?.message ?? t('slugHint')}
                {...register('slug', {
                  onChange: () => {
                    setIsSlugAutomatic(false);
                  },
                })}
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
                error={Boolean(errors.descriptionAr)}
                helperText={errors.descriptionAr?.message}
                {...register('descriptionAr')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('descriptionEn')}
                dir="ltr"
                multiline
                minRows={3}
                error={Boolean(errors.descriptionEn)}
                helperText={errors.descriptionEn?.message}
                {...register('descriptionEn')}
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={onClose} disabled={mutation.isPending} color="inherit">
            {t('cancel')}
          </Button>
          <Button type="submit" variant="contained" disabled={mutation.isPending}>
            {t(mutation.isPending ? 'saving' : 'save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
