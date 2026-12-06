import AssignmentIndOutlinedIcon from '@mui/icons-material/AssignmentIndOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import CampaignOutlinedIcon from '@mui/icons-material/CampaignOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import ChevronLeftRoundedIcon from '@mui/icons-material/ChevronLeftRounded';
import ChevronRightRoundedIcon from '@mui/icons-material/ChevronRightRounded';
import CloudOffRoundedIcon from '@mui/icons-material/CloudOffRounded';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import DarkModeRoundedIcon from '@mui/icons-material/DarkModeRounded';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import LightModeRoundedIcon from '@mui/icons-material/LightModeRounded';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import LogoutRoundedIcon from '@mui/icons-material/LogoutRounded';
import LocalMallOutlinedIcon from '@mui/icons-material/LocalMallOutlined';
import LocalShippingOutlinedIcon from '@mui/icons-material/LocalShippingOutlined';
import LocalOfferOutlinedIcon from '@mui/icons-material/LocalOfferOutlined';
import MenuRoundedIcon from '@mui/icons-material/MenuRounded';
import PointOfSaleOutlinedIcon from '@mui/icons-material/PointOfSaleOutlined';
import ReceiptLongOutlinedIcon from '@mui/icons-material/ReceiptLongOutlined';
import SellOutlinedIcon from '@mui/icons-material/SellOutlined';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import StorefrontOutlinedIcon from '@mui/icons-material/StorefrontOutlined';
import SyncRoundedIcon from '@mui/icons-material/SyncRounded';
import TranslateRoundedIcon from '@mui/icons-material/TranslateRounded';
import WarehouseOutlinedIcon from '@mui/icons-material/WarehouseOutlined';
import WifiRoundedIcon from '@mui/icons-material/WifiRounded';
import {
  Avatar,
  Box,
  ButtonBase,
  Chip,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Stack,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
  type SxProps,
  type SvgIconProps,
} from '@mui/material';
import { alpha, type Theme } from '@mui/material/styles';
import { SearchSelect } from '@royalmarket/ui';
import { useMemo, useRef, useState, type ElementType, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { posAppUrl } from '@/app/config';
import { BrandMark } from '@/components/BrandMark';
import { useCurrentUser, useLogout } from '@/features/auth/useAuth';
import { useOrderRealtime } from '@/features/orders/useOrderRealtime';
import { hasPermission, resolveMembership, useOrganizationStore } from '@/store/organizationStore';
import { useUiStore } from '@/store/uiStore';

const drawerWidth = 280;
const miniDrawerWidth = 92;
const headerHeight = 72;

interface NavItem {
  labelKey: string;
  path: string;
  icon: ElementType<SvgIconProps>;
  permission?: string;
  anyPermissions?: string[];
  external?: boolean;
  section: 'overview' | 'catalog' | 'procurement' | 'sales' | 'marketing' | 'access' | 'system';
}

const navItems: NavItem[] = [
  { labelKey: 'dashboard', path: '/', icon: DashboardOutlinedIcon, section: 'overview' },
  {
    labelKey: 'products',
    path: '/catalog/products',
    icon: Inventory2OutlinedIcon,
    permission: 'catalog.view',
    section: 'catalog',
  },
  {
    labelKey: 'categories',
    path: '/catalog/categories',
    icon: CategoryOutlinedIcon,
    permission: 'catalog.view',
    section: 'catalog',
  },
  {
    labelKey: 'stockCounts',
    path: '/inventory/counts',
    icon: FactCheckOutlinedIcon,
    permission: 'inventory.view',
    section: 'catalog',
  },
  {
    labelKey: 'inventory',
    path: '/inventory',
    icon: WarehouseOutlinedIcon,
    permission: 'inventory.view',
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
    labelKey: 'suppliers',
    path: '/procurement/suppliers',
    icon: BusinessOutlinedIcon,
    permission: 'suppliers.view',
    section: 'procurement',
  },
  {
    labelKey: 'purchases',
    path: '/procurement/purchases',
    icon: ReceiptLongOutlinedIcon,
    permission: 'purchases.view',
    section: 'procurement',
  },
  {
    labelKey: 'orders',
    path: '/orders',
    icon: LocalMallOutlinedIcon,
    permission: 'orders.view',
    section: 'sales',
  },
  {
    labelKey: 'cashier',
    path: posAppUrl,
    icon: PointOfSaleOutlinedIcon,
    permission: 'pos.sell',
    external: true,
    section: 'sales',
  },
  {
    labelKey: 'cashierManagement',
    path: '/sales/pos',
    icon: ReceiptLongOutlinedIcon,
    anyPermissions: ['pos.view', 'reports.view_sales'],
    section: 'sales',
  },
  {
    labelKey: 'delivery',
    path: '/delivery',
    icon: LocalShippingOutlinedIcon,
    anyPermissions: ['orders.assign_delivery', 'delivery.view_assigned'],
    section: 'sales',
  },
  {
    labelKey: 'promotions',
    path: '/marketing/promotions',
    icon: LocalOfferOutlinedIcon,
    permission: 'promotions.manage',
    section: 'marketing',
  },
  {
    labelKey: 'banners',
    path: '/marketing/banners',
    icon: CampaignOutlinedIcon,
    permission: 'promotions.manage',
    section: 'marketing',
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

interface SidebarProps {
  compact: boolean;
  headerAction?: ReactNode;
  onNavigate?: () => void;
}

export default function AdminLayout() {
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up('lg'));
  const mobileSidebarTriggerRef = useRef<HTMLButtonElement>(null);
  const mobileSidebarCloseRef = useRef<HTMLButtonElement>(null);
  const [profileAnchor, setProfileAnchor] = useState<HTMLElement | null>(null);
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: user } = useCurrentUser();
  const logout = useLogout();
  const selectedOrganizationId = useOrganizationStore((state) => state.selectedOrganizationId);
  const selectOrganization = useOrganizationStore((state) => state.selectOrganization);
  const mode = useUiStore((state) => state.mode);
  const sidebarExpanded = useUiStore((state) => state.sidebarExpanded);
  const mobileSidebarOpen = useUiStore((state) => state.mobileSidebarOpen);
  const toggleMode = useUiStore((state) => state.toggleMode);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const openMobileSidebar = useUiStore((state) => state.openMobileSidebar);
  const closeMobileSidebar = useUiStore((state) => state.closeMobileSidebar);
  const membership = user ? resolveMembership(user, selectedOrganizationId) : null;
  const canViewOrders = hasPermission(membership, 'orders.view');
  const orderRealtimeStatus = useOrderRealtime({
    organizationId: membership?.organization.id ?? '',
    enabled: canViewOrders,
  });
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const compact = desktop && !sidebarExpanded;
  const currentDrawerWidth = compact ? miniDrawerWidth : drawerWidth;

  const visibleItems = useMemo(
    () =>
      navItems.filter(
        (item) =>
          (!item.permission || hasPermission(membership, item.permission)) &&
          (!item.anyPermissions ||
            item.anyPermissions.some((permission) => hasPermission(membership, permission))),
      ),
    [membership],
  );

  const displayName = user?.full_name.trim() || user?.phone_number || '';
  const initials = displayName.slice(0, 2).toUpperCase();
  const storeName = membership
    ? language === 'ar'
      ? membership.organization.name_ar
      : membership.organization.name_en
    : '';
  const activeItem = visibleItems.find(
    (item) =>
      !item.external &&
      (item.path === '/' ? location.pathname === '/' : location.pathname.startsWith(item.path)),
  );

  const handleLogout = async () => {
    await logout.mutateAsync();
    setProfileAnchor(null);
    void navigate('/login', { replace: true });
  };

  const handleOpenMobileSidebar = () => {
    mobileSidebarTriggerRef.current?.blur();
    openMobileSidebar();
  };

  const handleCloseMobileSidebar = () => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    closeMobileSidebar();
  };

  const renderSidebar = ({ compact: isCompact, headerAction, onNavigate }: SidebarProps) => (
    <Stack sx={{ height: '100%', minHeight: 0, bgcolor: 'background.paper' }}>
      <Stack
        direction="row"
        sx={{
          height: headerHeight,
          flexShrink: 0,
          px: isCompact ? 2 : 2.5,
          alignItems: 'center',
          justifyContent: isCompact ? 'center' : headerAction ? 'space-between' : 'flex-start',
        }}
      >
        <BrandMark compact={isCompact} />
        {!isCompact && headerAction}
      </Stack>
      <Divider />

      {user && user.employee_memberships.length > 1 ? (
        <Box sx={{ p: isCompact ? 1.5 : 2 }}>
          {isCompact ? (
            <Tooltip title={storeName} placement="right">
              <Box
                sx={{
                  height: 46,
                  borderRadius: 2.5,
                  bgcolor: (currentTheme) => alpha(currentTheme.palette.primary.main, 0.1),
                  color: 'primary.main',
                  display: 'grid',
                  placeItems: 'center',
                }}
              >
                <StorefrontOutlinedIcon fontSize="small" />
              </Box>
            </Tooltip>
          ) : (
            <>
              <Typography
                variant="caption"
                color="text.secondary"
                sx={{ display: 'block', mb: 0.75 }}
              >
                {t('currentStore')}
              </Typography>
              <SearchSelect
                size="small"
                label={t('currentStore')}
                value={membership?.organization.id ?? ''}
                options={user.employee_memberships.map((item) => ({
                  value: item.organization.id,
                  label: language === 'ar' ? item.organization.name_ar : item.organization.name_en,
                  keywords: [item.organization.name_ar, item.organization.name_en],
                }))}
                onChange={(value) => value && selectOrganization(value)}
              />
            </>
          )}
        </Box>
      ) : (
        <Box sx={{ px: isCompact ? 1.5 : 2, pt: 2 }}>
          <Tooltip title={isCompact ? storeName : ''} placement="right">
            <Stack
              direction="row"
              spacing={1.25}
              sx={{
                minHeight: 52,
                px: isCompact ? 0 : 1.5,
                alignItems: 'center',
                justifyContent: isCompact ? 'center' : 'flex-start',
                borderRadius: 2.5,
                bgcolor: (currentTheme) => alpha(currentTheme.palette.primary.main, 0.09),
                color: 'primary.dark',
              }}
            >
              <StorefrontOutlinedIcon fontSize="small" />
              {!isCompact && (
                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('currentStore')}
                  </Typography>
                  <Typography variant="subtitle2" noWrap>
                    {storeName}
                  </Typography>
                </Box>
              )}
            </Stack>
          </Tooltip>
        </Box>
      )}

      <List component="nav" sx={{ flex: 1, minHeight: 0, px: 1.5, py: 2, overflowY: 'auto' }}>
        {visibleItems.map((item, index) => {
          const Icon = item.icon;
          const showSection = item.section !== visibleItems[index - 1]?.section;
          const navigationContent = (
            <>
              <ListItemIcon
                sx={{ minWidth: isCompact ? 0 : 42, justifyContent: 'center', color: 'inherit' }}
              >
                <Icon fontSize="small" />
              </ListItemIcon>
              {!isCompact && (
                <ListItemText
                  primary={t(item.labelKey)}
                  slotProps={{ primary: { sx: { fontWeight: 650 } } }}
                />
              )}
            </>
          );
          const navigationSx: SxProps<Theme> = {
            minHeight: 48,
            mb: 0.5,
            px: isCompact ? 0 : 1.5,
            justifyContent: isCompact ? 'center' : 'flex-start',
            borderRadius: 2.5,
            color: 'text.secondary',
            '&:hover': {
              bgcolor: (currentTheme) => alpha(currentTheme.palette.primary.main, 0.07),
              color: 'text.primary',
            },
            '&.active': {
              bgcolor: (currentTheme) => alpha(currentTheme.palette.primary.main, 0.13),
              color: 'primary.dark',
              '&::before': {
                content: '""',
                position: 'absolute',
                insetInlineStart: 0,
                top: 10,
                bottom: 10,
                width: 3,
                borderRadius: 999,
                bgcolor: 'primary.main',
              },
              '& .MuiListItemIcon-root': { color: 'primary.main' },
            },
          };
          const navigationButton = item.external ? (
            <ListItemButton
              component="a"
              href={item.path}
              target="_blank"
              rel="noopener noreferrer"
              onClick={onNavigate}
              aria-label={isCompact ? t(item.labelKey) : undefined}
              sx={navigationSx}
            >
              {navigationContent}
            </ListItemButton>
          ) : (
            <ListItemButton
              component={NavLink}
              to={item.path}
              end={item.path === '/' || item.path === '/inventory'}
              onClick={onNavigate}
              aria-label={isCompact ? t(item.labelKey) : undefined}
              sx={navigationSx}
            >
              {navigationContent}
            </ListItemButton>
          );

          return (
            <Box key={item.path}>
              {showSection && !isCompact && (
                <Typography
                  variant="overline"
                  color="text.secondary"
                  sx={{ display: 'block', px: 1.5, pt: index === 0 ? 0 : 2, pb: 0.5 }}
                >
                  {t(item.section)}
                </Typography>
              )}
              {isCompact ? (
                <Tooltip title={t(item.labelKey)} placement="right">
                  {navigationButton}
                </Tooltip>
              ) : (
                navigationButton
              )}
            </Box>
          );
        })}
      </List>

      <Box sx={{ p: 1.5 }}>
        <ButtonBase
          onClick={(event) => setProfileAnchor(event.currentTarget)}
          sx={{
            width: '100%',
            minHeight: 58,
            px: isCompact ? 0 : 1,
            borderRadius: 2.5,
            justifyContent: isCompact ? 'center' : 'flex-start',
            textAlign: 'start',
            '&:hover': { bgcolor: 'action.hover' },
          }}
        >
          <Avatar sx={{ width: 38, height: 38, bgcolor: 'primary.main', fontSize: 14 }}>
            {initials}
          </Avatar>
          {!isCompact && (
            <Box sx={{ minWidth: 0, mx: 1.25 }}>
              <Typography variant="subtitle2" noWrap>
                {displayName}
              </Typography>
              <Typography variant="caption" color="text.secondary" noWrap>
                {membership?.employee_code}
              </Typography>
            </Box>
          )}
        </ButtonBase>
      </Box>
    </Stack>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: 'background.default' }}>
      <Box
        component="nav"
        sx={{
          display: { xs: 'none', lg: 'block' },
          width: currentDrawerWidth,
          flexShrink: 0,
          transition: theme.transitions.create('width', {
            duration: theme.transitions.duration.shorter,
          }),
        }}
      >
        <Drawer
          variant="permanent"
          open
          sx={{
            '& .MuiDrawer-paper': {
              width: currentDrawerWidth,
              overflowX: 'hidden',
              borderInlineEnd: '1px solid',
              borderColor: 'divider',
              transition: theme.transitions.create('width', {
                duration: theme.transitions.duration.shorter,
              }),
            },
          }}
        >
          {renderSidebar({ compact })}
        </Drawer>
      </Box>

      <Drawer
        variant="temporary"
        open={mobileSidebarOpen}
        onClose={handleCloseMobileSidebar}
        slotProps={{
          root: { keepMounted: true, disableRestoreFocus: true },
          transition: {
            onEntered: () => mobileSidebarCloseRef.current?.focus(),
            onExited: () => mobileSidebarTriggerRef.current?.focus(),
          },
        }}
        sx={{ display: { xs: 'block', lg: 'none' }, '& .MuiDrawer-paper': { width: drawerWidth } }}
      >
        {renderSidebar({
          compact: false,
          onNavigate: handleCloseMobileSidebar,
          headerAction: (
            <IconButton
              ref={mobileSidebarCloseRef}
              size="small"
              onClick={handleCloseMobileSidebar}
              aria-label={t('closeSidebar')}
            >
              {theme.direction === 'rtl' ? <ChevronRightRoundedIcon /> : <ChevronLeftRoundedIcon />}
            </IconButton>
          ),
        })}
      </Drawer>

      <Box component="main" sx={{ flex: 1, minWidth: 0 }}>
        <Box
          component="header"
          sx={{
            position: 'sticky',
            top: 0,
            zIndex: theme.zIndex.appBar,
            height: headerHeight,
            borderBottom: '1px solid',
            borderColor: 'divider',
            bgcolor: (currentTheme) => alpha(currentTheme.palette.background.paper, 0.88),
            backdropFilter: 'blur(16px)',
          }}
        >
          <Stack
            direction="row"
            spacing={1}
            sx={{ height: '100%', px: { xs: 2, md: 3 }, alignItems: 'center' }}
          >
            <Tooltip
              title={
                desktop
                  ? t(sidebarExpanded ? 'collapseSidebar' : 'expandSidebar')
                  : t('openSidebar')
              }
            >
              <IconButton
                ref={mobileSidebarTriggerRef}
                onClick={desktop ? toggleSidebar : handleOpenMobileSidebar}
                aria-label={
                  desktop
                    ? t(sidebarExpanded ? 'collapseSidebar' : 'expandSidebar')
                    : t('openSidebar')
                }
                aria-expanded={desktop ? sidebarExpanded : mobileSidebarOpen}
              >
                <MenuRoundedIcon />
              </IconButton>
            </Tooltip>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography variant="h5" component="h1" noWrap>
                {activeItem ? t(activeItem.labelKey) : t('adminPanel')}
              </Typography>
              <Typography variant="caption" color="text.secondary" noWrap sx={{ display: 'block' }}>
                {storeName}
              </Typography>
            </Box>
            {orderRealtimeStatus !== 'disabled' ? (
              <Tooltip title={t(`orderRealtime.${orderRealtimeStatus}Hint`)}>
                <Chip
                  data-testid="order-realtime-status"
                  size="small"
                  variant="outlined"
                  color={
                    orderRealtimeStatus === 'connected'
                      ? 'success'
                      : orderRealtimeStatus === 'connecting'
                        ? 'info'
                        : 'warning'
                  }
                  icon={
                    orderRealtimeStatus === 'connected' ? (
                      <WifiRoundedIcon />
                    ) : orderRealtimeStatus === 'polling' ? (
                      <CloudOffRoundedIcon />
                    ) : (
                      <SyncRoundedIcon />
                    )
                  }
                  label={t(`orderRealtime.${orderRealtimeStatus}`)}
                  sx={{ display: { xs: 'none', md: 'flex' }, fontWeight: 700 }}
                />
              </Tooltip>
            ) : null}
            <Tooltip title={t(mode === 'dark' ? 'lightMode' : 'darkMode')}>
              <IconButton onClick={toggleMode} aria-label={t('toggleTheme')}>
                {mode === 'dark' ? (
                  <LightModeRoundedIcon fontSize="small" />
                ) : (
                  <DarkModeRoundedIcon fontSize="small" />
                )}
              </IconButton>
            </Tooltip>
            <Tooltip title={t('switchLanguage')}>
              <IconButton
                onClick={() => void i18n.changeLanguage(language === 'ar' ? 'en' : 'ar')}
                aria-label={t('switchLanguage')}
              >
                <TranslateRoundedIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <ButtonBase
              onClick={(event) => setProfileAnchor(event.currentTarget)}
              aria-label={t('account')}
              sx={{ ml: 0.5, borderRadius: 2.5, p: 0.5 }}
            >
              <Avatar sx={{ width: 36, height: 36, bgcolor: 'primary.main', fontSize: 14 }}>
                {initials}
              </Avatar>
            </ButtonBase>
          </Stack>
        </Box>

        <Box sx={{ p: { xs: 2, sm: 3, xl: 4 }, maxWidth: 1600, mx: 'auto' }}>
          <Outlet />
        </Box>
      </Box>

      <Menu
        anchorEl={profileAnchor}
        open={Boolean(profileAnchor)}
        onClose={() => setProfileAnchor(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
      >
        <MenuItem onClick={() => void handleLogout()} disabled={logout.isPending}>
          <ListItemIcon>
            <LogoutRoundedIcon fontSize="small" />
          </ListItemIcon>
          {t('logout')}
        </MenuItem>
      </Menu>
    </Box>
  );
}
