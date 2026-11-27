import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import LocalMallOutlinedIcon from '@mui/icons-material/LocalMallOutlined';
import PaidOutlinedIcon from '@mui/icons-material/PaidOutlined';
import QueryStatsRoundedIcon from '@mui/icons-material/QueryStatsRounded';
import ReceiptLongOutlinedIcon from '@mui/icons-material/ReceiptLongOutlined';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import {
  Box,
  Card,
  CardActionArea,
  CardContent,
  Chip,
  Divider,
  Grid,
  Stack,
  Typography,
  type SvgIconProps,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import type { ElementType } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

interface QuickLink {
  titleKey: string;
  descriptionKey: string;
  path: string;
  icon: ElementType<SvgIconProps>;
  permission: string;
}

const quickLinks: QuickLink[] = [
  {
    titleKey: 'orders',
    descriptionKey: 'ordersDescription',
    path: '/orders',
    icon: LocalMallOutlinedIcon,
    permission: 'orders.view',
  },
  {
    titleKey: 'purchases',
    descriptionKey: 'purchasesDescription',
    path: '/procurement/purchases',
    icon: ReceiptLongOutlinedIcon,
    permission: 'purchases.view',
  },
  {
    titleKey: 'suppliers',
    descriptionKey: 'suppliersDescription',
    path: '/procurement/suppliers',
    icon: BusinessOutlinedIcon,
    permission: 'suppliers.view',
  },
  {
    titleKey: 'inventory',
    descriptionKey: 'inventoryDescription',
    path: '/inventory',
    icon: Inventory2OutlinedIcon,
    permission: 'inventory.view',
  },
  {
    titleKey: 'stockCounts',
    descriptionKey: 'stockCountsDescription',
    path: '/inventory/counts',
    icon: FactCheckOutlinedIcon,
    permission: 'inventory.view',
  },
  {
    titleKey: 'products',
    descriptionKey: 'productsDescription',
    path: '/catalog/products',
    icon: Inventory2OutlinedIcon,
    permission: 'catalog.view',
  },
  {
    titleKey: 'categories',
    descriptionKey: 'categoriesDescription',
    path: '/catalog/categories',
    icon: CategoryOutlinedIcon,
    permission: 'catalog.view',
  },
  {
    titleKey: 'brands',
    descriptionKey: 'brandsDescription',
    path: '/catalog/brands',
    icon: SellOutlinedIcon,
    permission: 'catalog.view',
  },
  {
    titleKey: 'employees',
    descriptionKey: 'employeesDescription',
    path: '/access/employees',
    icon: GroupsOutlinedIcon,
    permission: 'employees.view',
  },
  {
    titleKey: 'roles',
    descriptionKey: 'rolesDescription',
    path: '/access/roles',
    icon: ShieldOutlinedIcon,
    permission: 'roles.view',
  },
];

export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const isArabic = i18n.resolvedLanguage !== 'en';
  const displayName = user?.full_name.trim() || user?.phone_number || '';
  const storeName = membership
    ? isArabic
      ? membership.organization.name_ar
      : membership.organization.name_en
    : '';
  const visibleLinks = quickLinks.filter((link) => hasPermission(membership, link.permission));

  const stats = [
    { labelKey: 'salesToday', icon: PaidOutlinedIcon, color: '#4A9E72' },
    { labelKey: 'ordersToday', icon: LocalMallOutlinedIcon, color: '#3E7CC4' },
    { labelKey: 'lowStock', icon: Inventory2OutlinedIcon, color: '#E8A33D' },
    { labelKey: 'cashCollected', icon: ReceiptLongOutlinedIcon, color: '#9B72CF' },
  ];

  const readiness: Array<{ titleKey: string; descriptionKey: string; next?: boolean }> = [
    { titleKey: 'authentication', descriptionKey: 'authenticationReady' },
    { titleKey: 'permissions', descriptionKey: 'permissionsReady' },
    { titleKey: 'procurementModule', descriptionKey: 'procurementReady' },
    { titleKey: 'ordersModule', descriptionKey: 'ordersNextStep' },
  ];

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={2}
        sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
      >
        <Box>
          <Typography variant="h3" component="h2">
            {t('greeting', { name: displayName })}
          </Typography>
          <Typography color="text.secondary" sx={{ mt: 0.5 }}>
            {t('dashboardSubtitle', { store: storeName })}
          </Typography>
        </Box>
        <Chip
          icon={<CheckCircleRoundedIcon />}
          label={t('systemConnected')}
          color="success"
          variant="outlined"
          sx={{ alignSelf: { xs: 'flex-start', sm: 'center' }, fontWeight: 650 }}
        />
      </Stack>

      <Grid container spacing={2}>
        {stats.map(({ labelKey, icon: Icon, color }) => (
          <Grid key={labelKey} size={{ xs: 12, sm: 6, xl: 3 }}>
            <Card sx={{ height: '100%' }}>
              <CardContent>
                <Stack
                  direction="row"
                  sx={{ alignItems: 'flex-start', justifyContent: 'space-between' }}
                >
                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      {t(labelKey)}
                    </Typography>
                    <Typography variant="h3" sx={{ mt: 1 }}>
                      —
                    </Typography>
                  </Box>
                  <Box
                    sx={{
                      width: 46,
                      height: 46,
                      borderRadius: 2.5,
                      display: 'grid',
                      placeItems: 'center',
                      bgcolor: alpha(color, 0.12),
                      color,
                    }}
                  >
                    <Icon fontSize="small" />
                  </Box>
                </Stack>
                <Typography variant="caption" color="text.secondary">
                  {t('awaitingModuleData')}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Grid container spacing={3}>
        <Grid size={{ xs: 12, lg: 8 }}>
          <Card sx={{ height: '100%', minHeight: 360 }}>
            <CardContent sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
              <Box>
                <Typography variant="h5">{t('salesActivity')}</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                  {t('salesActivityDescription')}
                </Typography>
              </Box>
              <Stack
                spacing={1.25}
                sx={{
                  flex: 1,
                  minHeight: 240,
                  alignItems: 'center',
                  justifyContent: 'center',
                  textAlign: 'center',
                }}
              >
                <Box
                  sx={{
                    width: 64,
                    height: 64,
                    borderRadius: 3,
                    display: 'grid',
                    placeItems: 'center',
                    bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                    color: 'primary.main',
                  }}
                >
                  <QueryStatsRoundedIcon fontSize="large" />
                </Box>
                <Typography variant="h6">{t('noSalesData')}</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 420 }}>
                  {t('noSalesDataHint')}
                </Typography>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, lg: 4 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Typography variant="h5">{t('quickAccess')}</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5, mb: 2 }}>
                {t('quickAccessDescription')}
              </Typography>
              <Stack divider={<Divider flexItem />}>
                {visibleLinks.map(({ titleKey, descriptionKey, path, icon: Icon }) => (
                  <CardActionArea
                    key={path}
                    onClick={() => void navigate(path)}
                    sx={{ borderRadius: 2.5, px: 1, py: 1.25 }}
                  >
                    <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
                      <Box
                        sx={{
                          width: 42,
                          height: 42,
                          flex: '0 0 auto',
                          borderRadius: 2.25,
                          display: 'grid',
                          placeItems: 'center',
                          bgcolor: (theme) => alpha(theme.palette.primary.main, 0.1),
                          color: 'primary.main',
                        }}
                      >
                        <Icon fontSize="small" />
                      </Box>
                      <Box sx={{ minWidth: 0 }}>
                        <Typography variant="subtitle2">{t(titleKey)}</Typography>
                        <Typography variant="caption" color="text.secondary">
                          {t(descriptionKey)}
                        </Typography>
                      </Box>
                    </Stack>
                  </CardActionArea>
                ))}
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Card>
        <CardContent>
          <Typography variant="h5">{t('systemReadiness')}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5, mb: 2.5 }}>
            {t('systemReadinessDescription')}
          </Typography>
          <Grid container spacing={2}>
            {readiness.map(({ titleKey, descriptionKey, next }) => (
              <Grid key={titleKey} size={{ xs: 12, md: 6, xl: 3 }}>
                <Box
                  sx={{
                    height: '100%',
                    p: 2,
                    borderRadius: 3,
                    border: '1px solid',
                    borderColor: 'divider',
                    bgcolor: next
                      ? 'transparent'
                      : (theme) => alpha(theme.palette.success.main, 0.06),
                  }}
                >
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 0.75 }}>
                    <CheckCircleRoundedIcon
                      color={next ? 'disabled' : 'success'}
                      fontSize="small"
                    />
                    <Typography variant="subtitle1">{t(titleKey)}</Typography>
                    <Chip
                      size="small"
                      label={t(next ? 'nextStep' : 'ready')}
                      color={next ? 'default' : 'success'}
                      variant="outlined"
                    />
                  </Stack>
                  <Typography variant="body2" color="text.secondary">
                    {t(descriptionKey)}
                  </Typography>
                </Box>
              </Grid>
            ))}
          </Grid>
        </CardContent>
      </Card>
    </Stack>
  );
}
