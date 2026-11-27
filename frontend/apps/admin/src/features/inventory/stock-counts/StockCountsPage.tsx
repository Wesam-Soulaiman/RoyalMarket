import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CancelOutlinedIcon from '@mui/icons-material/CancelOutlined';
import CheckCircleOutlineRoundedIcon from '@mui/icons-material/CheckCircleOutlineRounded';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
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
  Grid,
  IconButton,
  InputAdornment,
  LinearProgress,
  MenuItem,
  Pagination,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import {
  inventoryApi,
  normalizeApiError,
  type StockCountSession,
  type StockCountStatus,
} from '@royalmarket/api-client';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import { useCurrentUser } from '@/features/auth/useAuth';
import StockCountCreateDialog from '@/features/inventory/stock-counts/StockCountCreateDialog';
import StockCountLinesDialog from '@/features/inventory/stock-counts/StockCountLinesDialog';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;

export default function StockCountsPage() {
  const { t, i18n } = useTranslation('stockCounts');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canCount = hasPermission(membership, 'inventory.count');
  const canApprove = hasPermission(membership, 'inventory.adjust');
  const isArabic = i18n.resolvedLanguage !== 'en';
  const language = isArabic ? 'ar-SY' : 'en-US';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [statusFilter, setStatusFilter] = useState<StockCountStatus | 'all'>('all');
  const [createOpen, setCreateOpen] = useState(false);
  const [detailsId, setDetailsId] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<StockCountSession | null>(null);
  const rootKey = ['inventory', organizationId, 'stock-counts'] as const;

  const query = useQuery({
    queryKey: [...rootKey, 'list', page, deferredSearch, statusFilter],
    queryFn: () =>
      inventoryApi.getStockCounts(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(statusFilter !== 'all' ? { status: statusFilter } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const summaryQuery = useQuery({
    queryKey: [...rootKey, 'summary'],
    queryFn: () => inventoryApi.getStockCountSummary(organizationId),
    enabled: Boolean(organizationId),
  });
  const sessions = query.data?.results ?? [];
  const pageCount = Math.max(1, Math.ceil((query.data?.count ?? 0) / PAGE_SIZE));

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
              flex: '0 0 auto',
              borderRadius: 3,
              display: 'grid',
              placeItems: 'center',
              bgcolor: (theme) => alpha(theme.palette.primary.main, 0.12),
              color: 'primary.main',
            }}
          >
            <FactCheckOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 780 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        {canCount ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setCreateOpen(true)}
          >
            {t('newSession')}
          </Button>
        ) : null}
      </Stack>

      {!canCount ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Grid container spacing={2}>
        <SummaryCard
          label={t('draftSessions')}
          value={summaryQuery.data?.draft ?? 0}
          loading={summaryQuery.isLoading}
          color="warning"
          icon={<PendingActionsOutlinedIcon />}
        />
        <SummaryCard
          label={t('completedSessions')}
          value={summaryQuery.data?.completed ?? 0}
          loading={summaryQuery.isLoading}
          color="success"
          icon={<CheckCircleOutlineRoundedIcon />}
        />
        <SummaryCard
          label={t('cancelledSessions')}
          value={summaryQuery.data?.cancelled ?? 0}
          loading={summaryQuery.isLoading}
          color="error"
          icon={<CancelOutlinedIcon />}
        />
      </Grid>

      <Card sx={{ position: 'relative' }}>
        {query.isFetching && !query.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Grid container spacing={1.5}>
              <Grid size={{ xs: 12, md: 8 }}>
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
                />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField
                  select
                  label={t('statusFilter')}
                  value={statusFilter}
                  onChange={(event) => {
                    setStatusFilter(event.target.value as StockCountStatus | 'all');
                    setPage(1);
                  }}
                >
                  {(['all', 'draft', 'completed', 'cancelled'] as const).map((value) => (
                    <MenuItem key={value} value={value}>
                      {t(`status.${value}`)}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
            </Grid>

            {query.isError ? (
              <Alert
                severity="error"
                action={<Button onClick={() => void query.refetch()}>{t('retry')}</Button>}
              >
                {t('loadError')}
              </Alert>
            ) : query.isLoading ? (
              <Grid container spacing={2}>
                {Array.from({ length: 6 }, (_, index) => (
                  <Grid key={index} size={{ xs: 12, lg: 6 }}>
                    <Skeleton height={190} borderRadius={18} />
                  </Grid>
                ))}
              </Grid>
            ) : sessions.length === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <FactCheckOutlinedIcon color="disabled" sx={{ fontSize: 52 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">{t('emptyDescription')}</Typography>
              </Stack>
            ) : (
              <Grid container spacing={2}>
                {sessions.map((session) => (
                  <Grid key={session.id} size={{ xs: 12, lg: 6 }}>
                    <SessionCard
                      session={session}
                      isArabic={isArabic}
                      language={language}
                      canCancel={canCount}
                      onOpen={() => setDetailsId(session.id)}
                      onCancel={() => setCancelTarget(session)}
                    />
                  </Grid>
                ))}
              </Grid>
            )}

            {pageCount > 1 ? (
              <Stack sx={{ alignItems: 'center' }}>
                <Pagination
                  page={page}
                  count={pageCount}
                  onChange={(_event, value) => setPage(value)}
                />
              </Stack>
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {createOpen ? (
        <StockCountCreateDialog
          organizationId={organizationId}
          onClose={() => setCreateOpen(false)}
          onCreated={(sessionId) => {
            setCreateOpen(false);
            setDetailsId(sessionId);
          }}
        />
      ) : null}
      {detailsId ? (
        <StockCountLinesDialog
          organizationId={organizationId}
          sessionId={detailsId}
          canCount={canCount}
          canApprove={canApprove}
          onClose={() => setDetailsId(null)}
        />
      ) : null}
      {cancelTarget ? (
        <CancelSessionDialog
          organizationId={organizationId}
          session={cancelTarget}
          rootKey={rootKey}
          onClose={() => setCancelTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function SummaryCard({
  label,
  value,
  loading,
  color,
  icon,
}: {
  label: string;
  value?: number;
  loading: boolean;
  color: 'warning' | 'success' | 'error';
  icon: React.ReactNode;
}) {
  return (
    <Grid size={{ xs: 12, sm: 4 }}>
      <Card sx={{ height: '100%' }}>
        <CardContent>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
            <Box>
              <Typography variant="body2" color="text.secondary">
                {label}
              </Typography>
              <Typography variant="h3" sx={{ mt: 0.75 }}>
                {loading ? <Skeleton width={40} /> : (value ?? 0)}
              </Typography>
            </Box>
            <Box
              sx={{
                width: 48,
                height: 48,
                borderRadius: 2.5,
                display: 'grid',
                placeItems: 'center',
                bgcolor: (theme) => alpha(theme.palette[color].main, 0.11),
                color: `${color}.main`,
              }}
            >
              {icon}
            </Box>
          </Stack>
        </CardContent>
      </Card>
    </Grid>
  );
}

function SessionCard({
  session,
  isArabic,
  language,
  canCancel,
  onOpen,
  onCancel,
}: {
  session: StockCountSession;
  isArabic: boolean;
  language: string;
  canCancel: boolean;
  onOpen: () => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation('stockCounts');
  const progress = session.line_count
    ? Math.round((session.counted_count / session.line_count) * 100)
    : 0;
  const statusColor =
    session.status === 'completed'
      ? 'success'
      : session.status === 'cancelled'
        ? 'error'
        : 'warning';
  return (
    <Card variant="outlined" sx={{ height: '100%' }}>
      <CardContent>
        <Stack spacing={2}>
          <Stack direction="row" spacing={1.5} sx={{ justifyContent: 'space-between' }}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="h6" noWrap>
                {session.title}
              </Typography>
              <Typography variant="caption" color="text.secondary" dir="ltr">
                {session.code}
              </Typography>
            </Box>
            <Chip size="small" color={statusColor} label={t(`status.${session.status}`)} />
          </Stack>
          <Grid container spacing={1.25}>
            <Grid size={{ xs: 6 }}>
              <Typography variant="caption" color="text.secondary">
                {t('warehouse')}
              </Typography>
              <Typography variant="body2">
                {isArabic ? session.warehouse_name_ar : session.warehouse_name_en}
              </Typography>
            </Grid>
            <Grid size={{ xs: 6 }}>
              <Typography variant="caption" color="text.secondary">
                {t('scopeLabel')}
              </Typography>
              <Typography variant="body2">{t(`scope.${session.scope}`)}</Typography>
            </Grid>
            <Grid size={{ xs: 6 }}>
              <Typography variant="caption" color="text.secondary">
                {t('snapshotAt')}
              </Typography>
              <Typography variant="body2">
                {new Intl.DateTimeFormat(language, { dateStyle: 'medium' }).format(
                  new Date(session.snapshot_at),
                )}
              </Typography>
            </Grid>
            <Grid size={{ xs: 6 }}>
              <Typography variant="caption" color="text.secondary">
                {t('variances')}
              </Typography>
              <Typography variant="body2">{session.variance_count}</Typography>
            </Grid>
          </Grid>
          <Box>
            <Stack direction="row" sx={{ justifyContent: 'space-between', mb: 0.75 }}>
              <Typography variant="caption" color="text.secondary">
                {t('countProgress')}
              </Typography>
              <Typography variant="caption" sx={{ fontWeight: 700 }}>
                {session.counted_count}/{session.line_count} · {progress}%
              </Typography>
            </Stack>
            <LinearProgress
              variant="determinate"
              value={progress}
              color={progress === 100 ? 'success' : 'primary'}
              sx={{ height: 7, borderRadius: 999 }}
            />
          </Box>
          <Stack direction="row" spacing={0.5} sx={{ justifyContent: 'flex-end' }}>
            <Tooltip title={t(session.status === 'draft' ? 'continueCount' : 'viewReport')}>
              <IconButton size="small" onClick={onOpen}>
                <VisibilityOutlinedIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            {session.status === 'draft' && canCancel ? (
              <Tooltip title={t('cancelSession')}>
                <IconButton size="small" color="error" onClick={onCancel}>
                  <CancelOutlinedIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            ) : null}
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}

function CancelSessionDialog({
  organizationId,
  session,
  rootKey,
  onClose,
}: {
  organizationId: string;
  session: StockCountSession;
  rootKey: readonly string[];
  onClose: () => void;
}) {
  const { t } = useTranslation('stockCounts');
  const queryClient = useQueryClient();
  const [reason, setReason] = useState('');
  const mutation = useMutation({
    mutationFn: () => inventoryApi.cancelStockCount(organizationId, session.id, reason.trim()),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rootKey });
      toast.success(t('cancelSuccess'));
      onClose();
    },
    onError: (error) => toast.error(normalizeApiError(error).message || t('cancelError')),
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{t('cancelTitle')}</DialogTitle>
      <DialogContent>
        <TextField
          autoFocus
          label={t('cancellationReason')}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          multiline
          minRows={3}
          sx={{ mt: 1 }}
          required
        />
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={onClose} disabled={mutation.isPending}>
          {t('back')}
        </Button>
        <Button
          variant="contained"
          color="error"
          onClick={() => mutation.mutate()}
          disabled={!reason.trim() || mutation.isPending}
        >
          {t(mutation.isPending ? 'cancelling' : 'confirmCancel')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
