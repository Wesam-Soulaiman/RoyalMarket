import AddRoundedIcon from '@mui/icons-material/AddRounded';
import AdminPanelSettingsOutlinedIcon from '@mui/icons-material/AdminPanelSettingsOutlined';
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  Pagination,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  accessControlApi,
  normalizeApiError,
  type AccessPermission,
  type AccessRole,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { authQueryKey, useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;
const rolesKey = (organizationId: string) => ['access', organizationId, 'roles'] as const;
const permissionsKey = (organizationId: string) =>
  ['access', organizationId, 'permissions'] as const;

export default function RolesPage() {
  const { t, i18n } = useTranslation('roles');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'roles.manage');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formTarget, setFormTarget] = useState<AccessRole | 'new' | null>(null);

  const query = useQuery({
    queryKey: [...rolesKey(organizationId), page, deferredSearch, showInactive],
    queryFn: () =>
      accessControlApi.getRoles(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(!showInactive ? { is_active: true } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const permissionsQuery = useQuery({
    queryKey: permissionsKey(organizationId),
    queryFn: () => accessControlApi.getPermissions(organizationId, { page_size: 100 }),
    enabled: Boolean(organizationId),
    staleTime: 10 * 60_000,
  });
  const roles = query.data?.results ?? [];
  const total = query.data?.count ?? 0;

  const statusMutation = useMutation({
    mutationFn: ({ role, active }: { role: AccessRole; active: boolean }) =>
      accessControlApi.setRoleActive(organizationId, role.id, active),
    onSuccess: async (_role, variables) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: rolesKey(organizationId) }),
        queryClient.invalidateQueries({ queryKey: authQueryKey }),
      ]);
      toast.success(t(variables.active ? 'messages.activated' : 'messages.deactivated'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.statusError')),
  });

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{ justifyContent: 'space-between', alignItems: { md: 'flex-start' } }}
      >
        <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
          <Box
            sx={{
              width: 52,
              height: 52,
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              bgcolor: (theme) => alpha(theme.palette.primary.main, 0.12),
              color: 'primary.main',
            }}
          >
            <AdminPanelSettingsOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 760 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        {canManage ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setFormTarget('new')}
          >
            {t('addRole')}
          </Button>
        ) : null}
      </Stack>

      {!canManage ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Card sx={{ position: 'relative' }}>
        {query.isFetching && !query.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
              <TextField
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setPage(1);
                }}
                placeholder={t('searchPlaceholder')}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <SearchRoundedIcon fontSize="small" />
                      </InputAdornment>
                    ),
                  },
                }}
                sx={{ flex: 1 }}
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={showInactive}
                    onChange={(event) => {
                      setShowInactive(event.target.checked);
                      setPage(1);
                    }}
                  />
                }
                label={t('showInactive')}
                sx={{ m: 0 }}
              />
            </Stack>

            {query.isLoading ? <RoleSkeleton /> : null}
            {query.isError ? <Alert severity="error">{t('loadError')}</Alert> : null}
            {query.isSuccess && total === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <AdminPanelSettingsOutlinedIcon color="primary" sx={{ fontSize: 52 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : null}

            <Grid container spacing={2}>
              {roles.map((role) => {
                const name = isArabic ? role.name_ar : role.name_en;
                const secondary = isArabic ? role.name_en : role.name_ar;
                const description = isArabic
                  ? role.description_ar || role.description_en
                  : role.description_en || role.description_ar;
                return (
                  <Grid key={role.id} size={{ xs: 12, lg: 6 }}>
                    <Card
                      variant="outlined"
                      data-testid="role-card"
                      data-role-id={role.id}
                      data-role-name-en={role.name_en}
                      sx={{ height: '100%', opacity: role.is_active ? 1 : 0.65 }}
                    >
                      <CardContent>
                        <Stack spacing={1.5}>
                          <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
                            <Box sx={{ minWidth: 0, flex: 1 }}>
                              <Typography variant="h6">{name}</Typography>
                              <Typography variant="caption" color="text.secondary">
                                {secondary}
                              </Typography>
                            </Box>
                            {canManage ? (
                              <Stack direction="row" spacing={0.25}>
                                <Tooltip title={t('edit')}>
                                  <IconButton
                                    aria-label={t('edit')}
                                    size="small"
                                    onClick={() => setFormTarget(role)}
                                  >
                                    <EditOutlinedIcon fontSize="small" />
                                  </IconButton>
                                </Tooltip>
                                <Tooltip title={t('copy')}>
                                  <IconButton
                                    aria-label={t('copy')}
                                    size="small"
                                    onClick={() =>
                                      setFormTarget({
                                        ...role,
                                        id: '',
                                        name_ar: `${role.name_ar} - ${t('copySuffix')}`,
                                        name_en: `${role.name_en} - Copy`,
                                      })
                                    }
                                  >
                                    <ContentCopyOutlinedIcon fontSize="small" />
                                  </IconButton>
                                </Tooltip>
                                <Tooltip title={t(role.is_active ? 'deactivate' : 'activate')}>
                                  <IconButton
                                    aria-label={t(role.is_active ? 'deactivate' : 'activate')}
                                    size="small"
                                    onClick={() =>
                                      statusMutation.mutate({ role, active: !role.is_active })
                                    }
                                  >
                                    {role.is_active ? (
                                      <VisibilityOffOutlinedIcon fontSize="small" />
                                    ) : (
                                      <VisibilityOutlinedIcon fontSize="small" />
                                    )}
                                  </IconButton>
                                </Tooltip>
                              </Stack>
                            ) : null}
                          </Stack>
                          {description ? (
                            <Typography color="text.secondary">{description}</Typography>
                          ) : null}
                          <Stack direction="row" spacing={0.75} sx={{ flexWrap: 'wrap', gap: 0.5 }}>
                            <Chip
                              color="primary"
                              variant="outlined"
                              label={t('permissionCount', { count: role.permission_codes.length })}
                            />
                            {!role.is_active ? <Chip label={t('inactive')} /> : null}
                          </Stack>
                        </Stack>
                      </CardContent>
                    </Card>
                  </Grid>
                );
              })}
            </Grid>

            {total > PAGE_SIZE ? (
              <Pagination
                page={page}
                count={Math.ceil(total / PAGE_SIZE)}
                onChange={(_event, value) => setPage(value)}
                sx={{ alignSelf: 'center' }}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {formTarget ? (
        <RoleFormDialog
          organizationId={organizationId}
          {...(formTarget === 'new' ? {} : { role: formTarget })}
          isCopy={formTarget !== 'new' && !formTarget.id}
          permissions={permissionsQuery.data?.results ?? []}
          permissionsLoading={permissionsQuery.isLoading}
          onClose={() => setFormTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function RoleFormDialog({
  organizationId,
  role,
  isCopy,
  permissions,
  permissionsLoading,
  onClose,
}: {
  organizationId: string;
  role?: AccessRole;
  isCopy: boolean;
  permissions: AccessPermission[];
  permissionsLoading: boolean;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation('roles');
  const queryClient = useQueryClient();
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [nameAr, setNameAr] = useState(role?.name_ar ?? '');
  const [nameEn, setNameEn] = useState(role?.name_en ?? '');
  const [descriptionAr, setDescriptionAr] = useState(role?.description_ar ?? '');
  const [descriptionEn, setDescriptionEn] = useState(role?.description_en ?? '');
  const [selected, setSelected] = useState<string[]>(role?.permission_codes ?? []);
  const grouped = useMemo(() => {
    const result = new Map<string, AccessPermission[]>();

    for (const permission of permissions) {
      const modulePermissions = result.get(permission.module) ?? [];
      modulePermissions.push(permission);
      result.set(permission.module, modulePermissions);
    }

    return result;
  }, [permissions]);
  const isEditing = Boolean(role?.id) && !isCopy;

  const mutation = useMutation({
    mutationFn: async () => {
      const payload = {
        name_ar: nameAr.trim(),
        name_en: nameEn.trim(),
        description_ar: descriptionAr.trim(),
        description_en: descriptionEn.trim(),
      };
      if (isEditing && role) {
        await accessControlApi.updateRole(organizationId, role.id, payload);
        return accessControlApi.setRolePermissions(organizationId, role.id, selected);
      }
      return accessControlApi.createRole(organizationId, {
        ...payload,
        permission_codes: selected,
      });
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: rolesKey(organizationId) }),
        queryClient.invalidateQueries({ queryKey: authQueryKey }),
      ]);
      toast.success(t(isEditing ? 'messages.updated' : 'messages.created'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.saveError')),
  });

  const toggleModule = (modulePermissions: AccessPermission[], checked: boolean) => {
    const codes = new Set(selected);
    for (const permission of modulePermissions) {
      if (checked) codes.add(permission.code);
      else codes.delete(permission.code);
    }
    setSelected([...codes]);
  };

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="lg">
      <DialogTitle>{t(isEditing ? 'editRole' : isCopy ? 'copyRole' : 'addRole')}</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2.5}>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('nameAr')}
                value={nameAr}
                onChange={(event) => setNameAr(event.target.value)}
                required
                autoFocus
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('nameEn')}
                value={nameEn}
                onChange={(event) => setNameEn(event.target.value)}
                required
                dir="ltr"
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('descriptionAr')}
                value={descriptionAr}
                onChange={(event) => setDescriptionAr(event.target.value)}
                multiline
                minRows={2}
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('descriptionEn')}
                value={descriptionEn}
                onChange={(event) => setDescriptionEn(event.target.value)}
                multiline
                minRows={2}
                dir="ltr"
              />
            </Grid>
          </Grid>

          <Box>
            <Typography variant="h6">{t('permissionsTitle')}</Typography>
            <Typography color="text.secondary">{t('permissionsDescription')}</Typography>
          </Box>
          {permissionsLoading ? <Skeleton height={240} borderRadius={16} /> : null}
          <Grid container spacing={1.5}>
            {[...grouped.entries()].map(([module, modulePermissions]) => {
              const selectedCount = modulePermissions.filter((item) =>
                selected.includes(item.code),
              ).length;
              const allSelected = selectedCount === modulePermissions.length;
              return (
                <Grid key={module} size={{ xs: 12, md: 6 }}>
                  <Card variant="outlined" sx={{ height: '100%' }}>
                    <CardContent>
                      <FormControlLabel
                        control={
                          <Checkbox
                            checked={allSelected}
                            indeterminate={selectedCount > 0 && !allSelected}
                            onChange={(event) =>
                              toggleModule(modulePermissions, event.target.checked)
                            }
                          />
                        }
                        label={
                          <Typography sx={{ fontWeight: 800 }}>
                            {t(`modules.${module}`, { defaultValue: module })}
                          </Typography>
                        }
                      />
                      <Stack>
                        {modulePermissions.map((permission) => (
                          <FormControlLabel
                            key={permission.code}
                            control={
                              <Checkbox
                                checked={selected.includes(permission.code)}
                                onChange={(event) =>
                                  setSelected((current) =>
                                    event.target.checked
                                      ? [...current, permission.code]
                                      : current.filter((code) => code !== permission.code),
                                  )
                                }
                              />
                            }
                            label={isArabic ? permission.name_ar : permission.name_en}
                          />
                        ))}
                      </Stack>
                    </CardContent>
                  </Card>
                </Grid>
              );
            })}
          </Grid>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('cancel')}</Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={!nameAr.trim() || !nameEn.trim() || permissionsLoading || mutation.isPending}
        >
          {t(mutation.isPending ? 'saving' : 'save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function RoleSkeleton() {
  return (
    <Grid container spacing={2} aria-hidden>
      {[1, 2, 3, 4].map((item) => (
        <Grid key={item} size={{ xs: 12, lg: 6 }}>
          <Skeleton height={165} borderRadius={16} />
        </Grid>
      ))}
    </Grid>
  );
}
