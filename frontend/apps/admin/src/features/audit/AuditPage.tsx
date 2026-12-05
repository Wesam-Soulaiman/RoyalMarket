import AssignmentIndOutlinedIcon from '@mui/icons-material/AssignmentIndOutlined';
import FilterAltOffOutlinedIcon from '@mui/icons-material/FilterAltOffOutlined';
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
  Divider,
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
  auditApi,
  normalizeApiError,
  type AuditLogEntry,
  type AuditSource,
} from '@royalmarket/api-client';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';

import { useCurrentUser } from '@/features/auth/useAuth';
import { DateTimePickerInput } from '@/components/inputs/DateTimePickerInput';
import { resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const PAGE_SIZE = 20;

export default function AuditPage() {
  const { t, i18n } = useTranslation('audit');
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const isArabic = i18n.resolvedLanguage !== 'en';
  const locale = isArabic ? 'ar-SY' : 'en-US';
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [action, setAction] = useState('');
  const [resourceType, setResourceType] = useState('');
  const [source, setSource] = useState<AuditSource | 'all'>('all');
  const [createdFrom, setCreatedFrom] = useState('');
  const [createdTo, setCreatedTo] = useState('');
  const [detailsTarget, setDetailsTarget] = useState<AuditLogEntry | null>(null);

  const query = useQuery({
    queryKey: [
      'audit',
      organizationId,
      page,
      deferredSearch,
      action,
      resourceType,
      source,
      createdFrom,
      createdTo,
    ],
    queryFn: () =>
      auditApi.getLogs(organizationId, {
        page,
        page_size: PAGE_SIZE,
        ...(deferredSearch.trim() ? { search: deferredSearch.trim() } : {}),
        ...(action.trim() ? { action: action.trim() } : {}),
        ...(resourceType.trim() ? { resource_type: resourceType.trim() } : {}),
        ...(source !== 'all' ? { event_source: source } : {}),
        ...(createdFrom ? { created_from: new Date(createdFrom).toISOString() } : {}),
        ...(createdTo ? { created_to: new Date(createdTo).toISOString() } : {}),
      }),
    enabled: Boolean(organizationId),
    placeholderData: keepPreviousData,
  });
  const logs = query.data?.results ?? [];
  const total = query.data?.count ?? 0;
  const hasFilters = Boolean(
    deferredSearch.trim() ||
    action.trim() ||
    resourceType.trim() ||
    source !== 'all' ||
    createdFrom ||
    createdTo,
  );

  const resetFilters = () => {
    setSearch('');
    setAction('');
    setResourceType('');
    setSource('all');
    setCreatedFrom('');
    setCreatedTo('');
    setPage(1);
  };

  return (
    <Stack spacing={3}>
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
          <AssignmentIndOutlinedIcon />
        </Box>
        <Box>
          <Typography variant="h3" component="h2">
            {t('title')}
          </Typography>
          <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 820 }}>
            {t('subtitle')}
          </Typography>
        </Box>
      </Stack>

      <Card>
        <CardContent>
          <Grid container spacing={1.5}>
            <Grid size={{ xs: 12, lg: 5 }}>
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
            <Grid size={{ xs: 12, sm: 6, lg: 2.5 }}>
              <TextField
                label={t('action')}
                value={action}
                onChange={(event) => {
                  setAction(event.target.value);
                  setPage(1);
                }}
                placeholder="orders.order.cancelled"
                dir="ltr"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2.5 }}>
              <TextField
                label={t('resourceType')}
                value={resourceType}
                onChange={(event) => {
                  setResourceType(event.target.value);
                  setPage(1);
                }}
                placeholder="orders.order"
                dir="ltr"
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 2 }}>
              <TextField
                select
                label={t('source')}
                value={source}
                onChange={(event) => {
                  setSource(event.target.value as AuditSource | 'all');
                  setPage(1);
                }}
              >
                <MenuItem value="all">{t('allSources')}</MenuItem>
                {(['api', 'admin', 'system', 'worker'] as const).map((item) => (
                  <MenuItem key={item} value={item}>
                    {t(`sources.${item}`)}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 4 }}>
              <DateTimePickerInput
                name="audit-created-from"
                label={t('createdFrom')}
                value={createdFrom}
                onChange={(value) => {
                  setCreatedFrom(value);
                  setPage(1);
                }}
                maxDateTime={createdTo}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 4 }}>
              <DateTimePickerInput
                name="audit-created-to"
                label={t('createdTo')}
                value={createdTo}
                onChange={(value) => {
                  setCreatedTo(value);
                  setPage(1);
                }}
                minDateTime={createdFrom}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, lg: 4 }} sx={{ display: 'flex' }}>
              <Button
                fullWidth
                variant="outlined"
                startIcon={<FilterAltOffOutlinedIcon />}
                onClick={resetFilters}
                disabled={!hasFilters}
              >
                {t('resetFilters')}
              </Button>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      <Card sx={{ position: 'relative' }}>
        {query.isFetching && !query.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={1.5}>
            {query.isLoading ? <AuditSkeleton /> : null}
            {query.isError ? (
              <Alert severity="error">
                {normalizeApiError(query.error).message || t('loadError')}
              </Alert>
            ) : null}
            {query.isSuccess && total === 0 ? (
              <Stack spacing={1} sx={{ py: 7, alignItems: 'center', textAlign: 'center' }}>
                <AssignmentIndOutlinedIcon color="primary" sx={{ fontSize: 54 }} />
                <Typography variant="h5">{t('emptyTitle')}</Typography>
                <Typography color="text.secondary">
                  {t(hasFilters ? 'emptyFilteredDescription' : 'emptyDescription')}
                </Typography>
              </Stack>
            ) : null}

            {logs.map((entry) => (
              <AuditEntryCard
                key={entry.id}
                entry={entry}
                locale={locale}
                onDetails={() => setDetailsTarget(entry)}
              />
            ))}

            {total > PAGE_SIZE ? (
              <Pagination
                page={page}
                count={Math.ceil(total / PAGE_SIZE)}
                onChange={(_event, value) => setPage(value)}
                sx={{ alignSelf: 'center', pt: 1 }}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {detailsTarget ? (
        <AuditDetailsDialog
          entry={detailsTarget}
          locale={locale}
          onClose={() => setDetailsTarget(null)}
        />
      ) : null}
    </Stack>
  );
}

function AuditEntryCard({
  entry,
  locale,
  onDetails,
}: {
  entry: AuditLogEntry;
  locale: string;
  onDetails: () => void;
}) {
  const { t } = useTranslation('audit');
  const actor = entry.actor_name || entry.actor_employee_code || t('systemActor');

  return (
    <Card
      variant="outlined"
      data-testid="audit-card"
      data-audit-action={entry.action}
      sx={{ boxShadow: 'none' }}
    >
      <CardContent>
        <Stack
          direction={{ xs: 'column', md: 'row' }}
          spacing={2}
          sx={{ alignItems: { md: 'center' } }}
        >
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
              <Typography variant="h6">{actionLabel(entry.action, t)}</Typography>
              <Chip size="small" variant="outlined" label={t(`sources.${entry.source}`)} />
            </Stack>
            <Typography
              variant="caption"
              color="text.secondary"
              dir="ltr"
              sx={{ display: 'block', mt: 0.25, overflowWrap: 'anywhere' }}
            >
              {entry.action}
            </Typography>
            <Stack
              direction={{ xs: 'column', sm: 'row' }}
              spacing={{ xs: 0.25, sm: 2 }}
              sx={{ mt: 1 }}
            >
              <Typography variant="body2">
                {t('actorValue', {
                  actor,
                  code: entry.actor_employee_code ? ` (${entry.actor_employee_code})` : '',
                })}
              </Typography>
              <Typography variant="body2" color="text.secondary" dir="ltr">
                {entry.resource_type}:{entry.resource_id}
              </Typography>
            </Stack>
          </Box>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <Typography variant="body2" color="text.secondary">
              {new Intl.DateTimeFormat(locale, {
                dateStyle: 'medium',
                timeStyle: 'short',
              }).format(new Date(entry.created_at))}
            </Typography>
            <Tooltip title={t('viewDetails')}>
              <IconButton aria-label={t('viewDetails')} onClick={onDetails}>
                <VisibilityOutlinedIcon />
              </IconButton>
            </Tooltip>
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}

function AuditDetailsDialog({
  entry,
  locale,
  onClose,
}: {
  entry: AuditLogEntry;
  locale: string;
  onClose: () => void;
}) {
  const { t } = useTranslation('audit');
  const actor = entry.actor_name || entry.actor_employee_code || t('systemActor');

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="lg">
      <DialogTitle>{t('detailsTitle')}</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2.5}>
          <Grid container spacing={2}>
            <DetailValue label={t('action')} value={entry.action} ltr />
            <DetailValue
              label={t('resource')}
              value={`${entry.resource_type}:${entry.resource_id}`}
              ltr
            />
            <DetailValue
              label={t('actor')}
              value={`${actor}${entry.actor_employee_code ? ` (${entry.actor_employee_code})` : ''}`}
            />
            <DetailValue label={t('source')} value={t(`sources.${entry.source}`)} />
            <DetailValue
              label={t('occurredAt')}
              value={new Intl.DateTimeFormat(locale, {
                dateStyle: 'full',
                timeStyle: 'medium',
              }).format(new Date(entry.created_at))}
            />
            <DetailValue label={t('requestId')} value={entry.request_id || t('unavailable')} ltr />
            <DetailValue label={t('ipAddress')} value={entry.ip_address || t('unavailable')} ltr />
            <DetailValue label={t('userAgent')} value={entry.user_agent || t('unavailable')} ltr />
          </Grid>
          <Divider />
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 6 }}>
              <JsonPanel title={t('oldValues')} value={entry.old_values} />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <JsonPanel title={t('newValues')} value={entry.new_values} />
            </Grid>
            <Grid size={12}>
              <JsonPanel title={t('metadata')} value={entry.metadata} />
            </Grid>
          </Grid>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('close')}</Button>
      </DialogActions>
    </Dialog>
  );
}

function DetailValue({
  label,
  value,
  ltr = false,
}: {
  label: string;
  value: string;
  ltr?: boolean;
}) {
  return (
    <Grid size={{ xs: 12, md: 6 }}>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography dir={ltr ? 'ltr' : undefined} sx={{ overflowWrap: 'anywhere' }}>
        {value}
      </Typography>
    </Grid>
  );
}

function JsonPanel({ title, value }: { title: string; value: Record<string, unknown> }) {
  const { t } = useTranslation('audit');
  const hasData = Object.keys(value).length > 0;
  return (
    <Box>
      <Typography variant="subtitle2" sx={{ mb: 0.75 }}>
        {title}
      </Typography>
      <Box
        component="pre"
        dir="ltr"
        sx={{
          m: 0,
          p: 1.5,
          minHeight: 80,
          maxHeight: 280,
          overflow: 'auto',
          borderRadius: 2,
          border: 1,
          borderColor: 'divider',
          bgcolor: (theme) => alpha(theme.palette.text.primary, 0.035),
          fontFamily: "'Cascadia Code', Consolas, monospace",
          fontSize: 12,
          whiteSpace: 'pre-wrap',
          overflowWrap: 'anywhere',
        }}
      >
        {hasData ? JSON.stringify(value, null, 2) : t('noData')}
      </Box>
    </Box>
  );
}

function AuditSkeleton() {
  return (
    <Stack spacing={1.5} aria-hidden>
      {[1, 2, 3, 4, 5].map((item) => (
        <Skeleton key={item} height={118} borderRadius={16} />
      ))}
    </Stack>
  );
}

function actionLabel(action: string, t: ReturnType<typeof useTranslation<'audit'>>['t']): string {
  const parts = action.split('.');
  const moduleName = parts[0] ?? action;
  const verb = parts.at(-1) ?? action;
  const readableVerb = verb.replaceAll('_', ' ');
  return `${t(`modules.${moduleName}`, { defaultValue: moduleName })} — ${t(`actions.${verb}`, {
    defaultValue: readableVerb,
  })}`;
}
