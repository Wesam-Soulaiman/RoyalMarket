import { zodResolver } from '@hookform/resolvers/zod';
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Grid,
  TextField,
} from '@mui/material';
import {
  normalizeApiError,
  procurementApi,
  type Supplier,
  type SupplierWritePayload,
} from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';
import { z } from 'zod';

interface SupplierFormDialogProps {
  organizationId: string;
  supplier?: Supplier;
  onClose: () => void;
}

const supplierSchema = z.object({
  nameAr: z.string().trim().min(1),
  nameEn: z.string().trim().min(1),
  contactName: z.string(),
  phoneNumber: z.string(),
  whatsappNumber: z.string(),
  email: z.union([z.literal(''), z.email()]),
  addressAr: z.string(),
  addressEn: z.string(),
  notes: z.string(),
  openingBalanceUsd: z
    .string()
    .refine((value) => Number.isFinite(Number(value)) && Number(value) >= 0),
});

type SupplierFormValues = z.infer<typeof supplierSchema>;

export default function SupplierFormDialog({
  organizationId,
  supplier,
  onClose,
}: SupplierFormDialogProps) {
  const { t } = useTranslation('suppliers');
  const queryClient = useQueryClient();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SupplierFormValues>({
    resolver: zodResolver(supplierSchema),
    defaultValues: {
      nameAr: supplier?.name_ar ?? '',
      nameEn: supplier?.name_en ?? '',
      contactName: supplier?.contact_name ?? '',
      phoneNumber: supplier?.phone_number ?? '',
      whatsappNumber: supplier?.whatsapp_number ?? '',
      email: supplier?.email ?? '',
      addressAr: supplier?.address_ar ?? '',
      addressEn: supplier?.address_en ?? '',
      notes: supplier?.notes ?? '',
      openingBalanceUsd: supplier?.opening_balance_usd ?? '0.0000',
    },
  });

  const mutation = useMutation({
    mutationFn: (payload: SupplierWritePayload) =>
      supplier
        ? procurementApi.updateSupplier(organizationId, supplier.id, payload)
        : procurementApi.createSupplier(organizationId, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['procurement', organizationId] });
      toast.success(t(supplier ? 'updateSuccess' : 'createSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('saveError')),
  });

  const submit = (values: SupplierFormValues) => {
    mutation.mutate({
      name_ar: values.nameAr.trim(),
      name_en: values.nameEn.trim(),
      contact_name: values.contactName.trim(),
      phone_number: values.phoneNumber.trim(),
      whatsapp_number: values.whatsappNumber.trim(),
      email: values.email.trim(),
      address_ar: values.addressAr.trim(),
      address_en: values.addressEn.trim(),
      notes: values.notes.trim(),
      opening_balance_usd: values.openingBalanceUsd,
    });
  };

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="md">
      <form onSubmit={(event) => void handleSubmit(submit)(event)} noValidate>
        <DialogTitle>{t(supplier ? 'editTitle' : 'createTitle')}</DialogTitle>
        <DialogContent>
          <Grid container spacing={2} sx={{ pt: 1 }}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                autoFocus
                label={t('nameAr')}
                dir="rtl"
                required
                error={Boolean(errors.nameAr)}
                helperText={errors.nameAr ? t('requiredField') : undefined}
                {...register('nameAr')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('nameEn')}
                dir="ltr"
                required
                error={Boolean(errors.nameEn)}
                helperText={errors.nameEn ? t('requiredField') : undefined}
                {...register('nameEn')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label={t('contactName')} {...register('contactName')} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('openingBalanceUsd')}
                type="number"
                error={Boolean(errors.openingBalanceUsd)}
                helperText={errors.openingBalanceUsd ? t('invalidAmount') : t('openingBalanceHint')}
                slotProps={{ htmlInput: { min: 0, step: 0.0001 } }}
                {...register('openingBalanceUsd')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label={t('phoneNumber')} dir="ltr" {...register('phoneNumber')} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label={t('whatsappNumber')} dir="ltr" {...register('whatsappNumber')} />
            </Grid>
            <Grid size={{ xs: 12 }}>
              <TextField
                label={t('email')}
                type="email"
                dir="ltr"
                error={Boolean(errors.email)}
                helperText={errors.email ? t('invalidEmail') : undefined}
                {...register('email')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('addressAr')}
                dir="rtl"
                multiline
                minRows={2}
                {...register('addressAr')}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('addressEn')}
                dir="ltr"
                multiline
                minRows={2}
                {...register('addressEn')}
              />
            </Grid>
            <Grid size={{ xs: 12 }}>
              <TextField label={t('notes')} multiline minRows={3} {...register('notes')} />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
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
