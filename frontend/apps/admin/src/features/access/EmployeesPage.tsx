import AddRoundedIcon from '@mui/icons-material/AddRounded';
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import ManageAccountsOutlinedIcon from '@mui/icons-material/ManageAccountsOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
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
  MenuItem,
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
  type AccessEmployee,
  type AccessEmployeeCreatePayload,
  type AccessRole,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { authQueryKey, useCurrentUser } from '@/features/auth/useAuth';
import { DatePickerInput } from '@/components/inputs/DatePickerInput';
import { DateTimePickerInput } from '@/components/inputs/DateTimePickerInput';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;
const employeesKey = (organizationId: string) => ['access', organizationId, 'employees'] as const;
const rolesKey = (organizationId: string) => ['access', organizationId, 'roles'] as const;
const employeeRolesKey = (organizationId: string, employeeId: string) =>
  ['access', organizationId, 'employees', employeeId, 'roles'] as const;

export default function EmployeesPage() {
  const { t, i18n } = useTranslation('employees');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'employees.manage');
  const canAssign = hasPermission(membership, 'employees.assign_roles');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [formTarget, setFormTarget] = useState<AccessEmployee | 'new' | null>(null);
  const [rolesTarget, setRolesTarget] = useState<AccessEmployee | null>(null);

  const query = useQuery({
    queryKey: [...employeesKey(organizationId), page, deferredSearch, showInactive],
    queryFn: () =>
      accessControlApi.getEmployees(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(!showInactive ? { is_active: true } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const employees = query.data?.results ?? [];
  const total = query.data?.count ?? 0;

  const statusMutation = useMutation({
    mutationFn: ({ employee, active }: { employee: AccessEmployee; active: boolean }) =>
      accessControlApi.setEmployeeActive(organizationId, employee.id, active),
    onSuccess: async (_employee, variables) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: employeesKey(organizationId) }),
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
            <BadgeOutlinedIcon />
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
            {t('addEmployee')}
          </Button>
        ) : null}
      </Stack>

      {!canManage && !canAssign ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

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

            {query.isLoading ? <EmployeeSkeleton /> : null}
            {query.isError ? <Alert severity="error">{t('loadError')}</Alert> : null}
            {query.isSuccess && total === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <BadgeOutlinedIcon color="primary" sx={{ fontSize: 52 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : null}

            <Grid container spacing={2}>
              {employees.map((employee) => {
                const jobTitle = isArabic
                  ? employee.job_title_ar || employee.job_title_en
                  : employee.job_title_en || employee.job_title_ar;
                return (
                  <Grid key={employee.id} size={{ xs: 12, md: 6, xl: 4 }}>
                    <Card
                      variant="outlined"
                      data-testid="employee-card"
                      data-employee-id={employee.id}
                      data-employee-code={employee.employee_code}
                      sx={{ height: '100%', opacity: employee.is_active ? 1 : 0.65 }}
                    >
                      <CardContent>
                        <Stack spacing={1.5}>
                          <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
                            <Box sx={{ flex: 1, minWidth: 0 }}>
                              <Typography variant="h6" noWrap>
                                {employee.full_name}
                              </Typography>
                              <Typography color="text.secondary" dir="ltr" noWrap>
                                {employee.phone_number}
                              </Typography>
                            </Box>
                            <Stack direction="row" spacing={0.25}>
                              {canAssign ? (
                                <Tooltip title={t('manageRoles')}>
                                  <IconButton
                                    aria-label={t('manageRoles')}
                                    size="small"
                                    onClick={() => setRolesTarget(employee)}
                                  >
                                    <ManageAccountsOutlinedIcon fontSize="small" />
                                  </IconButton>
                                </Tooltip>
                              ) : null}
                              {canManage ? (
                                <>
                                  <Tooltip title={t('edit')}>
                                    <IconButton
                                      aria-label={t('edit')}
                                      size="small"
                                      onClick={() => setFormTarget(employee)}
                                    >
                                      <EditOutlinedIcon fontSize="small" />
                                    </IconButton>
                                  </Tooltip>
                                  <Tooltip
                                    title={t(employee.is_active ? 'deactivate' : 'activate')}
                                  >
                                    <IconButton
                                      aria-label={t(employee.is_active ? 'deactivate' : 'activate')}
                                      size="small"
                                      onClick={() =>
                                        statusMutation.mutate({
                                          employee,
                                          active: !employee.is_active,
                                        })
                                      }
                                    >
                                      {employee.is_active ? (
                                        <VisibilityOffOutlinedIcon fontSize="small" />
                                      ) : (
                                        <VisibilityOutlinedIcon fontSize="small" />
                                      )}
                                    </IconButton>
                                  </Tooltip>
                                </>
                              ) : null}
                            </Stack>
                          </Stack>
                          <Stack direction="row" spacing={0.75} sx={{ flexWrap: 'wrap', gap: 0.5 }}>
                            <Chip
                              label={employee.employee_code}
                              color="primary"
                              variant="outlined"
                            />
                            {jobTitle ? <Chip label={jobTitle} variant="outlined" /> : null}
                            {!employee.is_active ? <Chip label={t('inactive')} /> : null}
                          </Stack>
                          <Typography variant="body2" color="text.secondary">
                            {(isArabic ? employee.branch_name_ar : employee.branch_name_en) ||
                              t('defaultBranch')}
                          </Typography>
                          {employee.hired_at ? (
                            <Typography variant="caption" color="text.secondary">
                              {t('hiredAtValue', {
                                date: new Intl.DateTimeFormat(isArabic ? 'ar-SY' : 'en').format(
                                  new Date(employee.hired_at),
                                ),
                              })}
                            </Typography>
                          ) : null}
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
        <EmployeeFormDialog
          organizationId={organizationId}
          {...(formTarget === 'new' ? {} : { employee: formTarget })}
          onClose={() => setFormTarget(null)}
        />
      ) : null}
      {rolesTarget ? (
        <EmployeeRolesDialog
          organizationId={organizationId}
          employee={rolesTarget}
          canAssign={canAssign}
          onClose={() => setRolesTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function EmployeeFormDialog({
  organizationId,
  employee,
  onClose,
}: {
  organizationId: string;
  employee?: AccessEmployee;
  onClose: () => void;
}) {
  const { t } = useTranslation('employees');
  const queryClient = useQueryClient();
  const [fullName, setFullName] = useState(employee?.full_name ?? '');
  const [phoneNumber, setPhoneNumber] = useState(employee?.phone_number ?? '+963');
  const [employeeCode, setEmployeeCode] = useState(employee?.employee_code ?? '');
  const [jobTitleAr, setJobTitleAr] = useState(employee?.job_title_ar ?? '');
  const [jobTitleEn, setJobTitleEn] = useState(employee?.job_title_en ?? '');
  const [hiredAt, setHiredAt] = useState(employee?.hired_at ?? '');
  const isEditing = Boolean(employee);

  const mutation = useMutation({
    mutationFn: () => {
      if (employee) {
        return accessControlApi.updateEmployee(organizationId, employee.id, {
          employee_code: employeeCode.trim(),
          job_title_ar: jobTitleAr.trim(),
          job_title_en: jobTitleEn.trim(),
          hired_at: hiredAt || null,
        });
      }
      const payload: AccessEmployeeCreatePayload = {
        phone_number: phoneNumber.trim(),
        full_name: fullName.trim(),
        employee_code: employeeCode.trim(),
        job_title_ar: jobTitleAr.trim(),
        job_title_en: jobTitleEn.trim(),
        hired_at: hiredAt || null,
      };
      return accessControlApi.createEmployee(organizationId, payload);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: employeesKey(organizationId) });
      toast.success(t(isEditing ? 'messages.updated' : 'messages.created'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.saveError')),
  });

  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="md">
      <DialogTitle>{t(isEditing ? 'editEmployee' : 'addEmployee')}</DialogTitle>
      <DialogContent dividers>
        <Grid container spacing={2}>
          {!isEditing ? (
            <Grid size={12}>
              <Alert severity="info">{t('activationHint')}</Alert>
            </Grid>
          ) : null}
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('fullName')}
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              disabled={isEditing}
              required
              autoFocus={!isEditing}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('phoneNumber')}
              value={phoneNumber}
              onChange={(event) => setPhoneNumber(event.target.value)}
              disabled={isEditing}
              required
              dir="ltr"
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('employeeCode')}
              value={employeeCode}
              onChange={(event) => setEmployeeCode(event.target.value)}
              required
              autoFocus={isEditing}
              dir="ltr"
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <DatePickerInput
              name="employee-hired-at"
              label={t('hiredAt')}
              value={hiredAt}
              onChange={setHiredAt}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('jobTitleAr')}
              value={jobTitleAr}
              onChange={(event) => setJobTitleAr(event.target.value)}
            />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('jobTitleEn')}
              value={jobTitleEn}
              onChange={(event) => setJobTitleEn(event.target.value)}
              dir="ltr"
            />
          </Grid>
        </Grid>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('cancel')}</Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={
            !employeeCode.trim() ||
            (!isEditing && (!fullName.trim() || phoneNumber.trim().length < 8)) ||
            mutation.isPending
          }
        >
          {t(mutation.isPending ? 'saving' : 'save')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function EmployeeRolesDialog({
  organizationId,
  employee,
  canAssign,
  onClose,
}: {
  organizationId: string;
  employee: AccessEmployee;
  canAssign: boolean;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation('employees');
  const queryClient = useQueryClient();
  const isArabic = i18n.resolvedLanguage !== 'en';
  const [roleId, setRoleId] = useState('');
  const [expiresAt, setExpiresAt] = useState('');
  const rolesQuery = useQuery({
    queryKey: [...rolesKey(organizationId), 'active-options'],
    queryFn: () => accessControlApi.getRoles(organizationId, { page_size: 100, is_active: true }),
  });
  const assignmentsQuery = useQuery({
    queryKey: employeeRolesKey(organizationId, employee.id),
    queryFn: () => accessControlApi.getEmployeeRoles(organizationId, employee.id),
  });
  const assignments = assignmentsQuery.data?.results ?? [];
  const activeRoleIds = new Set(
    assignments
      .filter(
        (assignment) =>
          assignment.is_active &&
          (!assignment.expires_at || new Date(assignment.expires_at) > new Date()),
      )
      .map((assignment) => assignment.role),
  );
  const roleOptions = (rolesQuery.data?.results ?? []).filter(
    (role) => !activeRoleIds.has(role.id),
  );

  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: employeeRolesKey(organizationId, employee.id) }),
      queryClient.invalidateQueries({ queryKey: authQueryKey }),
    ]);
  };
  const assignMutation = useMutation({
    mutationFn: () =>
      accessControlApi.assignEmployeeRole(
        organizationId,
        employee.id,
        roleId,
        expiresAt ? new Date(expiresAt).toISOString() : null,
      ),
    onSuccess: async () => {
      setRoleId('');
      setExpiresAt('');
      await refresh();
      toast.success(t('messages.roleAssigned'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.roleError')),
  });
  const revokeMutation = useMutation({
    mutationFn: (assignmentId: string) =>
      accessControlApi.revokeEmployeeRole(organizationId, employee.id, assignmentId),
    onSuccess: async () => {
      await refresh();
      toast.success(t('messages.roleRevoked'));
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('messages.roleError')),
  });

  return (
    <Dialog
      open
      onClose={assignMutation.isPending || revokeMutation.isPending ? undefined : onClose}
      fullWidth
      maxWidth="md"
    >
      <DialogTitle>{t('rolesDialogTitle', { name: employee.full_name })}</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2.5}>
          {canAssign ? (
            <Card variant="outlined">
              <CardContent>
                <Grid container spacing={2} sx={{ alignItems: 'center' }}>
                  <Grid size={{ xs: 12, md: 5 }}>
                    <TextField
                      select
                      label={t('role')}
                      value={roleId}
                      onChange={(event) => setRoleId(event.target.value)}
                      disabled={rolesQuery.isLoading}
                    >
                      {roleOptions.map((role: AccessRole) => (
                        <MenuItem key={role.id} value={role.id}>
                          {isArabic ? role.name_ar : role.name_en}
                        </MenuItem>
                      ))}
                    </TextField>
                  </Grid>
                  <Grid size={{ xs: 12, md: 4 }}>
                    <DateTimePickerInput
                      name="employee-role-expires-at"
                      label={t('expiresAt')}
                      value={expiresAt}
                      onChange={setExpiresAt}
                      helperText={t('expiresAtHint')}
                    />
                  </Grid>
                  <Grid size={{ xs: 12, md: 3 }}>
                    <Button
                      fullWidth
                      variant="contained"
                      onClick={() => assignMutation.mutate()}
                      disabled={!roleId || assignMutation.isPending}
                    >
                      {t('assignRole')}
                    </Button>
                  </Grid>
                </Grid>
              </CardContent>
            </Card>
          ) : null}

          {assignmentsQuery.isLoading ? <Skeleton height={160} borderRadius={16} /> : null}
          {assignmentsQuery.isError ? <Alert severity="error">{t('rolesLoadError')}</Alert> : null}
          {assignmentsQuery.isSuccess && assignments.length === 0 ? (
            <Alert severity="info">{t('noRoles')}</Alert>
          ) : null}
          <Stack spacing={1}>
            {assignments.map((assignment) => {
              const expired = Boolean(
                assignment.expires_at && new Date(assignment.expires_at) <= new Date(),
              );
              const active = assignment.is_active && !expired;
              return (
                <Card
                  key={assignment.id}
                  variant="outlined"
                  data-testid="employee-role-card"
                  data-role-name-en={assignment.role_name_en}
                >
                  <CardContent>
                    <Stack
                      direction={{ xs: 'column', sm: 'row' }}
                      spacing={1.5}
                      sx={{ alignItems: { sm: 'center' } }}
                    >
                      <Box sx={{ flex: 1 }}>
                        <Typography variant="h6">
                          {isArabic ? assignment.role_name_ar : assignment.role_name_en}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {assignment.expires_at
                            ? t('expiresAtValue', {
                                date: new Intl.DateTimeFormat(isArabic ? 'ar-SY' : 'en', {
                                  dateStyle: 'medium',
                                  timeStyle: 'short',
                                }).format(new Date(assignment.expires_at)),
                              })
                            : t('noExpiry')}
                        </Typography>
                      </Box>
                      <Chip
                        color={active ? 'success' : 'default'}
                        label={t(active ? 'active' : expired ? 'expired' : 'revoked')}
                      />
                      {canAssign && active ? (
                        <Button color="error" onClick={() => revokeMutation.mutate(assignment.id)}>
                          {t('revokeRole')}
                        </Button>
                      ) : null}
                    </Stack>
                  </CardContent>
                </Card>
              );
            })}
          </Stack>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('close')}</Button>
      </DialogActions>
    </Dialog>
  );
}

function EmployeeSkeleton() {
  return (
    <Grid container spacing={2} aria-hidden>
      {[1, 2, 3, 4, 5, 6].map((item) => (
        <Grid key={item} size={{ xs: 12, md: 6, xl: 4 }}>
          <Skeleton height={220} borderRadius={16} />
        </Grid>
      ))}
    </Grid>
  );
}
