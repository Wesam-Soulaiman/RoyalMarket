import AssignmentIndOutlinedIcon from '@mui/icons-material/AssignmentIndOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import LogoutRoundedIcon from '@mui/icons-material/LogoutRounded';
import MenuRoundedIcon from '@mui/icons-material/MenuRounded';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import TranslateRoundedIcon from '@mui/icons-material/TranslateRounded';
import {
  AppBar,
  Avatar,
  Box,
  Button,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Select,
  Stack,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
  type SvgIconProps,
} from '@mui/material';
import { useMemo, useState, type ElementType, type MouseEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { colors } from '@/app/theme';
import { BrandMark } from '@/components/BrandMark';
import { useCurrentUser, useLogout } from '@/features/auth/useAuth';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';

const drawerWidth = 278;

interface NavItem {
  labelKey: string;
  path: string;
  icon: ElementType<SvgIconProps>;
  permission?: string;
  section?: string;
}

const navItems: NavItem[] = [
  { labelKey: 'dashboard', path: '/', icon: DashboardOutlinedIcon },
  {
    labelKey: 'categories',
    path: '/catalog/categories',
    icon: CategoryOutlinedIcon,
    permission: 'catalog.view',
    section: 'catalog',
  },
  {
    labelKey: 'brands',
    path: '/catalog/brands',
    icon: SellOutlinedIcon,
    permission: 'catalog.view',
    section: 'catalog',
  },
  {
    labelKey: 'employees',
    path: '/access/employees',
    icon: GroupsOutlinedIcon,
    permission: 'employees.view',
    section: 'access',
  },
  {
    labelKey: 'roles',
    path: '/access/roles',
    icon: ShieldOutlinedIcon,
    permission: 'roles.view',
    section: 'access',
  },
  {
    labelKey: 'audit',
    path: '/system/audit',
    icon: AssignmentIndOutlinedIcon,
    permission: 'audit.view',
    section: 'system',
  },
];

export default function AdminLayout() {
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up('lg'));
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileAnchor, setProfileAnchor] = useState<HTMLElement | null>(null);
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: user } = useCurrentUser();
  const logout = useLogout();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const selectOrganization = useOrganizationStore((state) => state.selectOrganization);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';

  const visibleItems = useMemo(
    () => navItems.filter((item) => !item.permission || hasPermission(membership, item.permission)),
    [membership],
  );

  const displayName = user?.full_name.trim() || user?.phone_number || '';
  const initials = displayName.slice(0, 2).toUpperCase();
  const activeLabel = visibleItems.find((item) =>
    item.path === '/' ? location.pathname === '/' : location.pathname.startsWith(item.path),
  );

  const handleLogout = async () => {
    await logout.mutateAsync();
    setProfileAnchor(null);
    void navigate('/login', { replace: true });
  };

  const openProfileMenu = (event: MouseEvent<HTMLElement>) => setProfileAnchor(event.currentTarget);

  const drawer = (
    <Stack sx={{ height: '100%', bgcolor: 'background.paper' }}>
      <Box sx={{ px: 2.5, py: 2.5 }}>
        <BrandMark />
      </Box>
      <Divider />
      {user && user.employee_memberships.length > 1 && (
        <Box sx={{ p: 2 }}>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.75 }}>
            {t('currentStore')}
          </Typography>
          <Select
            fullWidth
            size="small"
            value={membership?.organization.id ?? ''}
            onChange={(event) => selectOrganization(event.target.value)}
          >
            {user.employee_memberships.map((item) => (
              <MenuItem key={item.organization.id} value={item.organization.id}>
                {language === 'ar' ? item.organization.name_ar : item.organization.name_en}
              </MenuItem>
            ))}
          </Select>
        </Box>
      )}
      <List component="nav" sx={{ flex: 1, px: 1.5, py: 2, overflowY: 'auto' }}>
        {visibleItems.map((item, index) => {
          const Icon = item.icon;
          const showSection = item.section && item.section !== visibleItems[index - 1]?.section;
          return (
            <Box key={item.path}>
              {showSection && (
                <Typography
                  variant="overline"
                  color="text.secondary"
                  sx={{
                    display: 'block',
                    px: 1.5,
                    pt: index === 0 ? 0 : 2,
                    pb: 0.5,
                    fontWeight: 700,
                  }}
                >
                  {t(item.section ?? '')}
                </Typography>
              )}
              <ListItemButton
                component={NavLink}
                to={item.path}
                end={item.path === '/'}
                onClick={() => setMobileOpen(false)}
                sx={{
                  mb: 0.5,
                  borderRadius: 2.5,
                  color: 'text.secondary',
                  '&.active': {
                    bgcolor: 'primary.light',
                    color: 'primary.dark',
                    '& .MuiListItemIcon-root': { color: 'primary.main' },
                  },
                }}
              >
                <ListItemIcon sx={{ minWidth: 42, color: 'inherit' }}>
                  <Icon fontSize="small" />
                </ListItemIcon>
                <ListItemText
                  primary={t(item.labelKey)}
                  slotProps={{ primary: { sx: { fontWeight: 650 } } }}
                />
              </ListItemButton>
            </Box>
          );
        })}
      </List>
      <Box sx={{ p: 2 }}>
        <Box sx={{ bgcolor: 'primary.light', borderRadius: 3, p: 1.5 }}>
          <Typography variant="caption" color="primary.dark" sx={{ fontWeight: 700 }}>
            {membership?.organization.slug}
          </Typography>
          <Typography variant="body2" sx={{ mt: 0.25 }}>
            {t('employeeCode')}: {membership?.employee_code}
          </Typography>
        </Box>
      </Box>
    </Stack>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar
        position="fixed"
        color="inherit"
        elevation={0}
        sx={{
          width: { lg: `calc(100% - ${drawerWidth}px)` },
          ml: { lg: `${drawerWidth}px` },
          borderBottom: `1px solid ${colors.line}`,
          bgcolor: 'rgba(255,255,255,.92)',
          backdropFilter: 'blur(14px)',
        }}
      >
        <Toolbar sx={{ minHeight: { xs: 64, md: 72 } }}>
          {!desktop && (
            <IconButton edge="start" onClick={() => setMobileOpen(true)} aria-label={t('menu')}>
              <MenuRoundedIcon />
            </IconButton>
          )}
          <Typography variant="h3" component="h1" sx={{ flexGrow: 1, ml: 1 }}>
            {activeLabel ? t(activeLabel.labelKey) : t('adminPanel')}
          </Typography>
          <Tooltip title={t('switchLanguage')}>
            <IconButton onClick={() => void i18n.changeLanguage(language === 'ar' ? 'en' : 'ar')}>
              <TranslateRoundedIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          <Button
            color="inherit"
            onClick={openProfileMenu}
            sx={{ ml: 1, minWidth: 0, px: 0.75, borderRadius: 3 }}
          >
            <Avatar sx={{ width: 36, height: 36, bgcolor: 'primary.main', fontSize: 14 }}>
              {initials}
            </Avatar>
            <Box sx={{ display: { xs: 'none', sm: 'block' }, textAlign: 'start', mx: 1 }}>
              <Typography variant="body2" noWrap sx={{ fontWeight: 700, maxWidth: 180 }}>
                {displayName}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {membership?.employee_code}
              </Typography>
            </Box>
          </Button>
          <Menu
            anchorEl={profileAnchor}
            open={Boolean(profileAnchor)}
            onClose={() => setProfileAnchor(null)}
          >
            <MenuItem onClick={() => void handleLogout()} disabled={logout.isPending}>
              <ListItemIcon>
                <LogoutRoundedIcon fontSize="small" />
              </ListItemIcon>
              {t('logout')}
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { lg: drawerWidth }, flexShrink: { lg: 0 } }}>
        <Drawer
          variant={desktop ? 'permanent' : 'temporary'}
          open={desktop || mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            '& .MuiDrawer-paper': {
              width: drawerWidth,
              borderInlineEnd: `1px solid ${colors.line}`,
            },
          }}
        >
          {drawer}
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          width: { lg: `calc(100% - ${drawerWidth}px)` },
          minWidth: 0,
          pt: { xs: '64px', md: '72px' },
        }}
      >
        <Box sx={{ p: { xs: 2, sm: 3, xl: 4 }, maxWidth: 1600, mx: 'auto' }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
