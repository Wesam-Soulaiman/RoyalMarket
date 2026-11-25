import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import LocalMallOutlinedIcon from '@mui/icons-material/LocalMallOutlined';
import PaidOutlinedIcon from '@mui/icons-material/PaidOutlined';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import {
  Box,
  Card,
  CardActionArea,
  CardContent,
  Chip,
  Grid,
  Stack,
  Typography,
  type SvgIconProps,
} from '@mui/material';
import type { ElementType } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { useCurrentUser } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

interface QuickLink {
  title: string;
  description: string;
  path: string;
  icon: ElementType<SvgIconProps>;
  permission: string;
}

export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const isArabic = i18n.resolvedLanguage !== 'en';
  const storeName = membership
    ? isArabic
      ? membership.organization.name_ar
      : membership.organization.name_en
    : '';

  const links: QuickLink[] = [
    {
      title: t('categories'),
      description: isArabic ? 'بناء شجرة الأقسام المتداخلة' : 'Manage the nested category tree',
      path: '/catalog/categories',
      icon: CategoryOutlinedIcon,
      permission: 'catalog.view',
    },
    {
      title: t('brands'),
      description: isArabic ? 'إدارة العلامات التجارية' : 'Manage product brands',
      path: '/catalog/brands',
      icon: SellOutlinedIcon,
      permission: 'catalog.view',
    },
    {
      title: t('employees'),
      description: isArabic ? 'الحسابات وحالة الموظفين' : 'Employee accounts and status',
      path: '/access/employees',
      icon: GroupsOutlinedIcon,
      permission: 'employees.view',
    },
    {
      title: t('roles'),
      description: isArabic
        ? 'أدوار مخصصة وصلاحيات ديناميكية'
        : 'Custom roles and dynamic permissions',
      path: '/access/roles',
      icon: ShieldOutlinedIcon,
      permission: 'roles.view',
    },
  ];
  const visibleLinks = links.filter((link) => hasPermission(membership, link.permission));

  const stats = [
    { label: t('orders'), value: '—', icon: LocalMallOutlinedIcon, color: '#3E7CC4' },
    { label: t('sales'), value: '—', icon: PaidOutlinedIcon, color: '#4A9E72' },
    { label: t('lowStock'), value: '—', icon: Inventory2OutlinedIcon, color: '#E8A33D' },
  ];

  return (
    <Stack spacing={3}>
      <Card
        sx={{
          borderRadius: 4,
          color: 'common.white',
          border: 0,
          background: 'linear-gradient(120deg, #127A70 0%, #22B3A4 70%, #52CBBF 100%)',
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <Box
          aria-hidden="true"
          sx={{
            position: 'absolute',
            width: 260,
            height: 260,
            borderRadius: '50%',
            border: '48px solid rgba(255,255,255,.08)',
            insetInlineEnd: -70,
            top: -100,
          }}
        />
        <CardContent sx={{ p: { xs: 3, md: 4 }, position: 'relative' }}>
          <Chip
            label={storeName}
            sx={{ bgcolor: 'rgba(255,255,255,.16)', color: 'inherit', fontWeight: 700, mb: 2 }}
          />
          <Typography variant="h1" component="h2" sx={{ maxWidth: 660 }}>
            {t('foundationReady')}
          </Typography>
          <Typography sx={{ mt: 1.25, opacity: 0.86, maxWidth: 700 }}>
            {t('foundationDescription')}
          </Typography>
        </CardContent>
      </Card>

      <Box>
        <Typography variant="h2" sx={{ mb: 2 }}>
          {t('todayOverview')}
        </Typography>
        <Grid container spacing={2}>
          {stats.map(({ label, value, icon: Icon, color }) => (
            <Grid key={label} size={{ xs: 12, sm: 4 }}>
              <Card sx={{ height: '100%', borderRadius: 3 }}>
                <CardContent>
                  <Stack
                    direction="row"
                    sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}
                  >
                    <Box>
                      <Typography color="text.secondary" variant="body2">
                        {label}
                      </Typography>
                      <Typography variant="h2" sx={{ mt: 1 }}>
                        {value}
                      </Typography>
                    </Box>
                    <Box
                      sx={{
                        width: 44,
                        height: 44,
                        borderRadius: 2.5,
                        display: 'grid',
                        placeItems: 'center',
                        bgcolor: `${color}18`,
                        color,
                      }}
                    >
                      <Icon />
                    </Box>
                  </Stack>
                  <Typography variant="caption" color="text.secondary">
                    {t('pending')}
                  </Typography>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Box>

      {visibleLinks.length > 0 && (
        <Box>
          <Typography variant="h2" sx={{ mb: 2 }}>
            {t('quickAccess')}
          </Typography>
          <Grid container spacing={2}>
            {visibleLinks.map(({ title, description, path, icon: Icon }) => (
              <Grid key={path} size={{ xs: 12, md: 6 }}>
                <Card sx={{ height: '100%', borderRadius: 3 }}>
                  <CardActionArea onClick={() => void navigate(path)} sx={{ height: '100%' }}>
                    <CardContent>
                      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
                        <Box
                          sx={{
                            width: 48,
                            height: 48,
                            flex: '0 0 auto',
                            borderRadius: 3,
                            bgcolor: 'primary.light',
                            color: 'primary.dark',
                            display: 'grid',
                            placeItems: 'center',
                          }}
                        >
                          <Icon />
                        </Box>
                        <Box sx={{ flex: 1 }}>
                          <Typography variant="h3">{title}</Typography>
                          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                            {description}
                          </Typography>
                        </Box>
                        <ArrowForwardRoundedIcon
                          sx={{ transform: isArabic ? 'rotate(180deg)' : 'none' }}
                          color="action"
                        />
                      </Stack>
                    </CardContent>
                  </CardActionArea>
                </Card>
              </Grid>
            ))}
          </Grid>
        </Box>
      )}
    </Stack>
  );
}
