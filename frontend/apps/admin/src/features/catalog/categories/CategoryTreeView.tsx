import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CategoryRoundedIcon from '@mui/icons-material/CategoryRounded';
import ChevronRightRoundedIcon from '@mui/icons-material/ChevronRightRounded';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import { Box, Chip, IconButton, Paper, Stack, Tooltip, Typography } from '@mui/material';
import { alpha } from '@mui/material/styles';
import type { CategoryTreeNode } from '@royalmarket/api-client';
import { useTranslation } from 'react-i18next';

interface CategoryTreeViewProps {
  tree: CategoryTreeNode[];
  canManage: boolean;
  collapsedIds: Set<string>;
  forceExpanded: boolean;
  onToggle: (categoryId: string) => void;
  onAddChild: (categoryId: string) => void;
  onEdit: (category: CategoryTreeNode) => void;
  onStatusChange: (category: CategoryTreeNode) => void;
}

export default function CategoryTreeView(props: CategoryTreeViewProps) {
  return (
    <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
      <CategoryBranches {...props} nodes={props.tree} level={0} parentIsActive />
    </Box>
  );
}

function CategoryBranches({
  nodes,
  level,
  parentIsActive,
  canManage,
  collapsedIds,
  forceExpanded,
  onToggle,
  onAddChild,
  onEdit,
  onStatusChange,
}: CategoryTreeViewProps & {
  nodes: CategoryTreeNode[];
  level: number;
  parentIsActive: boolean;
}) {
  const { t, i18n } = useTranslation('catalog');
  const isArabic = i18n.resolvedLanguage !== 'en';

  return nodes.map((category) => {
    const hasChildren = category.children.length > 0;
    const isExpanded = forceExpanded || !collapsedIds.has(category.id);
    const canActivate = category.is_active || parentIsActive;
    const primaryName = isArabic ? category.name_ar : category.name_en;
    const secondaryName = isArabic ? category.name_en : category.name_ar;

    return (
      <Box component="li" key={category.id} sx={{ mt: level === 0 ? 1.25 : 1 }}>
        <Paper
          variant="outlined"
          sx={{
            p: { xs: 1.25, sm: 1.5 },
            opacity: category.is_active ? 1 : 0.7,
            bgcolor: category.is_active
              ? 'background.paper'
              : (theme) => alpha(theme.palette.text.disabled, 0.05),
            transition: 'border-color 160ms ease, background-color 160ms ease',
            '&:hover': { borderColor: 'primary.main' },
          }}
        >
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <IconButton
              size="small"
              aria-label={t(isExpanded ? 'collapseCategory' : 'expandCategory')}
              onClick={() => onToggle(category.id)}
              disabled={!hasChildren}
              sx={{
                visibility: hasChildren ? 'visible' : 'hidden',
                transform: isExpanded ? 'rotate(90deg)' : isArabic ? 'rotate(180deg)' : 'none',
                transition: 'transform 160ms ease',
              }}
            >
              <ChevronRightRoundedIcon fontSize="small" />
            </IconButton>

            <Box
              sx={{
                width: 40,
                height: 40,
                flex: '0 0 auto',
                borderRadius: 2.5,
                display: 'grid',
                placeItems: 'center',
                bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                color: 'primary.main',
              }}
            >
              <CategoryRoundedIcon fontSize="small" />
            </Box>

            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={{ xs: 0.25, sm: 1 }}
                sx={{ alignItems: { sm: 'center' } }}
              >
                <Typography variant="subtitle1" noWrap>
                  {primaryName}
                </Typography>
                <Typography variant="caption" color="text.secondary" noWrap>
                  {secondaryName}
                </Typography>
              </Stack>
              <Stack direction="row" spacing={0.75} sx={{ mt: 0.5, flexWrap: 'wrap', gap: 0.5 }}>
                <Chip label={category.slug} size="small" variant="outlined" />
                {hasChildren ? (
                  <Chip
                    label={t('childrenCount', { count: category.children.length })}
                    size="small"
                    variant="outlined"
                  />
                ) : null}
                {!category.is_active ? (
                  <Chip label={t('hidden')} size="small" color="default" />
                ) : null}
              </Stack>
            </Box>

            {canManage ? (
              <Stack direction="row" spacing={0.25}>
                {category.is_active ? (
                  <Tooltip title={t('addChild')}>
                    <IconButton
                      size="small"
                      color="primary"
                      aria-label={t('addChild')}
                      onClick={() => onAddChild(category.id)}
                    >
                      <AddRoundedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                ) : null}
                <Tooltip title={t('edit')}>
                  <IconButton size="small" aria-label={t('edit')} onClick={() => onEdit(category)}>
                    <EditOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
                <Tooltip
                  title={t(
                    category.is_active ? 'hide' : canActivate ? 'activate' : 'activateParentFirst',
                  )}
                >
                  <span>
                    <IconButton
                      size="small"
                      color={category.is_active ? 'default' : 'primary'}
                      aria-label={t(category.is_active ? 'hide' : 'activate')}
                      onClick={() => onStatusChange(category)}
                      disabled={!canActivate}
                    >
                      {category.is_active ? (
                        <VisibilityOffOutlinedIcon fontSize="small" />
                      ) : (
                        <VisibilityOutlinedIcon fontSize="small" />
                      )}
                    </IconButton>
                  </span>
                </Tooltip>
              </Stack>
            ) : null}
          </Stack>
        </Paper>

        {hasChildren && isExpanded ? (
          <Box
            component="ul"
            sx={{
              listStyle: 'none',
              my: 0,
              ps: { xs: 1.5, sm: 3.5 },
              ms: { xs: 1.5, sm: 3.25 },
              borderInlineStart: '1px dashed',
              borderColor: 'divider',
            }}
          >
            <CategoryBranches
              nodes={category.children}
              level={level + 1}
              parentIsActive={category.is_active}
              canManage={canManage}
              collapsedIds={collapsedIds}
              forceExpanded={forceExpanded}
              onToggle={onToggle}
              onAddChild={onAddChild}
              onEdit={onEdit}
              onStatusChange={onStatusChange}
              tree={category.children}
            />
          </Box>
        ) : null}
      </Box>
    );
  });
}
