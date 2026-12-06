import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  Switch,
  TextField,
} from '@mui/material';
import {
  normalizeApiError,
  posApi,
  type POSRegister,
  type POSRegisterWritePayload,
} from '@royalmarket/api-client';
import { SearchSelect } from '@royalmarket/ui';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'react-toastify';

interface POSRegisterDialogProps {
  organizationId: string;
  register?: POSRegister | undefined;
  onClose: () => void;
}

export default function POSRegisterDialog({
  organizationId,
  register,
  onClose,
}: POSRegisterDialogProps) {
  const { t } = useTranslation('pos');
  const queryClient = useQueryClient();
  const [code, setCode] = useState(register?.code ?? '');
  const [nameAr, setNameAr] = useState(register?.name_ar ?? '');
  const [nameEn, setNameEn] = useState(register?.name_en ?? '');
  const [branchId, setBranchId] = useState(register?.branch ?? '');
  const [warehouseId, setWarehouseId] = useState(register?.warehouse ?? '');
  const [isActive, setIsActive] = useState(register?.is_active ?? true);
  const [submitted, setSubmitted] = useState(false);

  const optionsQuery = useQuery({
    queryKey: ['pos-admin', organizationId, 'register-options'],
    queryFn: () => posApi.getRegisterOptions(organizationId),
    enabled: Boolean(organizationId),
  });
  const warehouses = useMemo(
    () =>
      (optionsQuery.data?.warehouses ?? []).filter(
        (warehouse) => !branchId || warehouse.branch_id === branchId,
      ),
    [branchId, optionsQuery.data?.warehouses],
  );
  const valid = Boolean(code.trim() && nameAr.trim() && nameEn.trim() && branchId && warehouseId);

  const mutation = useMutation({
    mutationFn: (payload: POSRegisterWritePayload) =>
      register
        ? posApi.updateRegister(organizationId, register.id, payload)
        : posApi.createRegister(organizationId, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['pos-admin', organizationId] });
      toast.success(t(register ? 'registerForm.updateSuccess' : 'registerForm.createSuccess'));
      onClose();
    },
    onError: (error) =>
      toast.error(normalizeApiError(error).message || t('registerForm.saveError')),
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitted(true);
    if (!valid) return;
    mutation.mutate({
      code: code.trim().toUpperCase(),
      name_ar: nameAr.trim(),
      name_en: nameEn.trim(),
      branch_id: branchId,
      warehouse_id: warehouseId,
      is_active: isActive,
    });
  };

  return (
    <Dialog open fullWidth maxWidth="md" onClose={mutation.isPending ? undefined : onClose}>
      <form onSubmit={submit} noValidate>
        <DialogTitle>
          {t(register ? 'registerForm.editTitle' : 'registerForm.createTitle')}
        </DialogTitle>
        <DialogContent>
          <Grid container spacing={2} sx={{ pt: 1 }}>
            {optionsQuery.isError ? (
              <Grid size={{ xs: 12 }}>
                <Alert severity="error">{t('registerForm.optionsError')}</Alert>
              </Grid>
            ) : null}
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                autoFocus
                required
                label={t('registerForm.code')}
                value={code}
                onChange={(event) => setCode(event.target.value.toUpperCase())}
                error={submitted && !code.trim()}
                helperText={t('registerForm.codeHint')}
                dir="ltr"
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                required
                label={t('registerForm.nameAr')}
                value={nameAr}
                onChange={(event) => setNameAr(event.target.value)}
                error={submitted && !nameAr.trim()}
                dir="rtl"
              />
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}>
              <TextField
                required
                label={t('registerForm.nameEn')}
                value={nameEn}
                onChange={(event) => setNameEn(event.target.value)}
                error={submitted && !nameEn.trim()}
                dir="ltr"
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <SearchSelect
                required
                label={t('registerForm.branch')}
                value={branchId}
                options={(optionsQuery.data?.branches ?? []).map((branch) => ({
                  value: branch.id,
                  label: `${branch.code} — ${branch.name_ar}`,
                  keywords: [branch.code, branch.name_ar, branch.name_en],
                }))}
                onChange={(value) => {
                  setBranchId(value ?? '');
                  setWarehouseId('');
                }}
                error={submitted && !branchId}
                disabled={optionsQuery.isLoading}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <SearchSelect
                required
                label={t('registerForm.warehouse')}
                value={warehouseId}
                options={warehouses.map((warehouse) => ({
                  value: warehouse.id,
                  label: `${warehouse.code} — ${warehouse.name_ar}`,
                  keywords: [warehouse.code, warehouse.name_ar, warehouse.name_en],
                }))}
                onChange={(value) => setWarehouseId(value ?? '')}
                error={submitted && !warehouseId}
                disabled={!branchId || optionsQuery.isLoading}
              />
            </Grid>
            <Grid size={{ xs: 12 }}>
              <FormControlLabel
                control={
                  <Switch
                    checked={isActive}
                    onChange={(event) => setIsActive(event.target.checked)}
                  />
                }
                label={t('registerForm.active')}
              />
              {!isActive ? (
                <Alert severity="warning" sx={{ mt: 1 }}>
                  {t('registerForm.inactiveHint')}
                </Alert>
              ) : null}
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
            {t('actions.cancel')}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={mutation.isPending || optionsQuery.isLoading}
          >
            {t(mutation.isPending ? 'actions.saving' : 'actions.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
