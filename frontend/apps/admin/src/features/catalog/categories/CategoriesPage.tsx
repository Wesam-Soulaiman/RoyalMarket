import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import KeyboardDoubleArrowDownRoundedIcon from '@mui/icons-material/KeyboardDoubleArrowDownRounded';
import KeyboardDoubleArrowUpRoundedIcon from '@mui/icons-material/KeyboardDoubleArrowUpRounded';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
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
  DialogContentText,
  DialogTitle,
  FormControlLabel,
  InputAdornment,
  LinearProgress,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { catalogApi, normalizeApiError, type CategoryTreeNode } from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { toast } from 'react-toastify';

import CategoryFormDialog from '@/features/catalog/categories/CategoryFormDialog';
import CategoryTreeView from '@/features/catalog/categories/CategoryTreeView';
import {
  categoryTreeQueryKey,
  countCategories,
  filterCategoryTree,
  flattenCategoryTree,
  getCategoryIds,
} from '@/features/catalog/categories/categoryTree';
import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

interface FormDialogState {
  category?: CategoryTreeNode;
  parentId?: string | null;
}

export default function CategoriesPage() {
  const { t, i18n } = useTranslation('catalog');
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const organizationId = membership?.organization.id ?? '';
  const canManage = hasPermission(membership, 'catalog.manage');
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [showInactive, setShowInactive] = useState(false);
  const [collapsedIds, setCollapsedIds] = useState<Set<string>>(() => new Set());
  const [formDialog, setFormDialog] = useState<FormDialogState | null>(null);
  const [statusTarget, setStatusTarget] = useState<CategoryTreeNode | null>(null);

  const categoryQuery = useQuery({
    queryKey: categoryTreeQueryKey(organizationId),
    queryFn: () => catalogApi.getCategoryTree(organizationId, true),
    enabled: Boolean(organizationId),
    staleTime: 60_000,
  });

  const tree = useMemo(() => categoryQuery.data ?? [], [categoryQuery.data]);
  const filteredTree = useMemo(
    () => filterCategoryTree(tree, deferredSearch, showInactive),
    [tree, deferredSearch, showInactive],
  );
  const totalCount = countCategories(tree);
  const hiddenCount = useMemo(
    () => flattenCategoryTree(tree).filter(({ category }) => !category.is_active).length,
    [tree],
  );
  const isSearchActive = Boolean(deferredSearch.trim());

  const statusMutation = useMutation({
    mutationFn: ({ category, isActive }: { category: CategoryTreeNode; isActive: boolean }) =>
      catalogApi.setCategoryActive(organizationId, category.id, isActive),
    onSuccess: async (_category, variables) => {
      await queryClient.invalidateQueries({ queryKey: categoryTreeQueryKey(organizationId) });
      toast.success(t(variables.isActive ? 'activateSuccess' : 'hideSuccess'));
      setStatusTarget(null);
    },
    onError: (error) => {
      const details = normalizeApiError(error);
      toast.error(details.message || t('statusError'));
    },
  });

  function toggleCategory(categoryId: string) {
    setCollapsedIds((current) => {
      const next = new Set(current);
      if (next.has(categoryId)) next.delete(categoryId);
      else next.add(categoryId);
      return next;
    });
  }

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{ alignItems: { md: 'flex-start' }, justifyContent: 'space-between' }}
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
            <CategoryOutlinedIcon />
          </Box>
          <Box>
            <Typography variant="h3" component="h2">
              {t('title')}
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: 720 }}>
              {t('subtitle')}
            </Typography>
          </Box>
        </Stack>
        {canManage ? (
          <Button
            variant="contained"
            startIcon={<AddRoundedIcon />}
            onClick={() => setFormDialog({ parentId: null })}
            sx={{ alignSelf: { xs: 'stretch', md: 'flex-start' } }}
          >
            {t('addRootCategory')}
          </Button>
        ) : null}
      </Stack>

      {!canManage ? <Alert severity="info">{t('readOnlyHint')}</Alert> : null}

      <Card>
        {categoryQuery.isFetching && !categoryQuery.isLoading ? (
          <LinearProgress sx={{ position: 'absolute', insetInline: 0, top: 0 }} />
        ) : null}
        <CardContent>
          <Stack spacing={2.25}>
            <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>
              <Chip label={t('totalCount', { count: totalCount })} color="primary" />
              <Chip label={t('rootCount', { count: tree.length })} variant="outlined" />
              <Chip label={t('hiddenCount', { count: hiddenCount })} variant="outlined" />
            </Stack>

            <Stack
              direction={{ xs: 'column', lg: 'row' }}
              spacing={1.5}
              sx={{ alignItems: { lg: 'center' } }}
            >
              <TextField
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t('searchPlaceholder')}
                aria-label={t('searchPlaceholder')}
                sx={{ flex: 1 }}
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
              <FormControlLabel
                control={
                  <Switch
                    checked={showInactive}
                    onChange={(event) => setShowInactive(event.target.checked)}
                  />
                }
                label={t('showHidden')}
                sx={{ m: 0, whiteSpace: 'nowrap' }}
              />
              <Stack direction="row" spacing={1}>
                <Button
                  variant="outlined"
                  color="inherit"
                  startIcon={<KeyboardDoubleArrowDownRoundedIcon />}
                  onClick={() => setCollapsedIds(new Set())}
                  disabled={tree.length === 0}
                >
                  {t('expandAll')}
                </Button>
                <Button
                  variant="outlined"
                  color="inherit"
                  startIcon={<KeyboardDoubleArrowUpRoundedIcon />}
                  onClick={() => setCollapsedIds(new Set(getCategoryIds(tree, true)))}
                  disabled={tree.length === 0}
                >
                  {t('collapseAll')}
                </Button>
              </Stack>
            </Stack>

            {categoryQuery.isLoading ? <CategoryTreeSkeleton /> : null}

            {categoryQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void categoryQuery.refetch()}>
                    {t('retry')}
                  </Button>
                }
              >
                {t('loadError')}
              </Alert>
            ) : null}

            {categoryQuery.isSuccess && tree.length === 0 ? (
              <EmptyState
                title={t('emptyTitle')}
                description={t('emptyDescription')}
                action={
                  canManage ? (
                    <Button
                      variant="contained"
                      startIcon={<AddRoundedIcon />}
                      onClick={() => setFormDialog({ parentId: null })}
                    >
                      {t('addCategory')}
                    </Button>
                  ) : undefined
                }
              />
            ) : null}

            {categoryQuery.isSuccess && tree.length > 0 && filteredTree.length === 0 ? (
              <EmptyState title={t('noResultsTitle')} description={t('noResultsDescription')} />
            ) : null}

            {filteredTree.length > 0 ? (
              <CategoryTreeView
                tree={filteredTree}
                canManage={canManage}
                collapsedIds={collapsedIds}
                forceExpanded={isSearchActive}
                onToggle={toggleCategory}
                onAddChild={(parentId) => setFormDialog({ parentId })}
                onEdit={(category) => setFormDialog({ category })}
                onStatusChange={setStatusTarget}
              />
            ) : null}
          </Stack>
        </CardContent>
      </Card>

      {formDialog ? (
        <CategoryFormDialog
          organizationId={organizationId}
          {...(formDialog.category ? { category: formDialog.category } : {})}
          {...(formDialog.parentId !== undefined ? { initialParentId: formDialog.parentId } : {})}
          tree={tree}
          onClose={() => setFormDialog(null)}
        />
      ) : null}

      <Dialog
        open={Boolean(statusTarget)}
        onClose={statusMutation.isPending ? undefined : () => setStatusTarget(null)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>
          {t(statusTarget?.is_active ? 'hideConfirmTitle' : 'activateConfirmTitle')}
        </DialogTitle>
        <DialogContent>
          <DialogContentText>
            {t(statusTarget?.is_active ? 'hideConfirmMessage' : 'activateConfirmMessage', {
              name:
                i18n.resolvedLanguage === 'en'
                  ? (statusTarget?.name_en ?? '')
                  : (statusTarget?.name_ar ?? ''),
            })}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button
            color="inherit"
            onClick={() => setStatusTarget(null)}
            disabled={statusMutation.isPending}
          >
            {t('cancel')}
          </Button>
          <Button
            variant="contained"
            color={statusTarget?.is_active ? 'warning' : 'primary'}
            disabled={!statusTarget || statusMutation.isPending}
            onClick={() => {
              if (statusTarget) {
                statusMutation.mutate({
                  category: statusTarget,
                  isActive: !statusTarget.is_active,
                });
              }
            }}
          >
            {t(statusTarget?.is_active ? 'confirmHide' : 'confirmActivate')}
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}

function CategoryTreeSkeleton() {
  return (
    <Stack spacing={1.25} aria-hidden>
      {[100, 88, 76, 94].map((width, index) => (
        <Box key={width} sx={{ ms: index === 1 || index === 2 ? { xs: 2, sm: 6 } : 0 }}>
          <Skeleton height={76} width={`${width}%`} borderRadius={14} />
        </Box>
      ))}
    </Stack>
  );
}

function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Stack spacing={1.25} sx={{ alignItems: 'center', textAlign: 'center', py: { xs: 5, md: 7 } }}>
      <Box
        sx={{
          width: 60,
          height: 60,
          borderRadius: 3,
          display: 'grid',
          placeItems: 'center',
          bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
          color: 'primary.main',
        }}
      >
        <CategoryOutlinedIcon />
      </Box>
      <Typography variant="h5">{title}</Typography>
      <Typography color="text.secondary" sx={{ maxWidth: 480 }}>
        {description}
      </Typography>
      {action ? <Box sx={{ pt: 1 }}>{action}</Box> : null}
    </Stack>
  );
}
