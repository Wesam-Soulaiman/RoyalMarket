/* eslint-disable react-refresh/only-export-components */
import { lazy, Suspense } from 'react';
import { createBrowserRouter } from 'react-router-dom';

import AdminLayout from '@/app/layouts/AdminLayout';
import {
  RedirectIfAuthenticated,
  RequireAuth,
  RequireAnyPermission,
  RequireEmployeeMembership,
  RequirePermission,
} from '@/app/router/guards';
import { FullPageLoader } from '@/components/FullPageLoader';
import LoginPage from '@/features/auth/LoginPage';

const DashboardPage = lazy(() => import('@/features/dashboard/DashboardPage'));
const CategoriesPage = lazy(() => import('@/features/catalog/categories/CategoriesPage'));
const BrandsPage = lazy(() => import('@/features/catalog/brands/BrandsPage'));
const ProductsPage = lazy(() => import('@/features/catalog/products/ProductsPage'));
const InventoryPage = lazy(() => import('@/features/inventory/InventoryPage'));
const StockCountsPage = lazy(() => import('@/features/inventory/stock-counts/StockCountsPage'));
const SuppliersPage = lazy(() => import('@/features/procurement/SuppliersPage'));
const PurchasesPage = lazy(() => import('@/features/procurement/PurchasesPage'));
const OrdersPage = lazy(() => import('@/features/orders/OrdersPage'));
const DeliveryPage = lazy(() => import('@/features/delivery/DeliveryPage'));
const EmployeesPage = lazy(() => import('@/features/access/EmployeesPage'));
const RolesPage = lazy(() => import('@/features/access/RolesPage'));
const AuditPage = lazy(() => import('@/features/audit/AuditPage'));
const PromotionsPage = lazy(() => import('@/features/marketing/PromotionsPage'));
const BannersPage = lazy(() => import('@/features/marketing/BannersPage'));
const POSManagementPage = lazy(() => import('@/features/pos/POSManagementPage'));
const OtpPasswordPage = lazy(() => import('@/features/auth/OtpPasswordPage'));
const NotFoundPage = lazy(() => import('@/features/shared/NotFoundPage'));

const lazyPage = (page: React.ReactNode) => (
  <Suspense fallback={<FullPageLoader />}>{page}</Suspense>
);

export const router = createBrowserRouter([
  {
    element: <RedirectIfAuthenticated />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/activate', element: lazyPage(<OtpPasswordPage mode="activation" />) },
      { path: '/forgot-password', element: lazyPage(<OtpPasswordPage mode="reset" />) },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <RequireEmployeeMembership />,
        children: [
          {
            element: <AdminLayout />,
            children: [
              { index: true, element: lazyPage(<DashboardPage />) },
              {
                element: <RequirePermission code="catalog.view" />,
                children: [
                  {
                    path: '/catalog/categories',
                    element: lazyPage(<CategoriesPage />),
                  },
                  {
                    path: '/catalog/brands',
                    element: lazyPage(<BrandsPage />),
                  },
                  {
                    path: '/catalog/products',
                    element: lazyPage(<ProductsPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="inventory.view" />,
                children: [
                  {
                    path: '/inventory',
                    element: lazyPage(<InventoryPage />),
                  },
                  {
                    path: '/inventory/counts',
                    element: lazyPage(<StockCountsPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="suppliers.view" />,
                children: [
                  {
                    path: '/procurement/suppliers',
                    element: lazyPage(<SuppliersPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="purchases.view" />,
                children: [
                  {
                    path: '/procurement/purchases',
                    element: lazyPage(<PurchasesPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="orders.view" />,
                children: [
                  {
                    path: '/orders',
                    element: lazyPage(<OrdersPage />),
                  },
                ],
              },
              {
                element: (
                  <RequireAnyPermission
                    codes={['orders.assign_delivery', 'delivery.view_assigned']}
                  />
                ),
                children: [
                  {
                    path: '/delivery',
                    element: lazyPage(<DeliveryPage />),
                  },
                ],
              },
              {
                element: <RequireAnyPermission codes={['pos.view', 'reports.view_sales']} />,
                children: [
                  {
                    path: '/sales/pos',
                    element: lazyPage(<POSManagementPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="employees.view" />,
                children: [
                  {
                    path: '/access/employees',
                    element: lazyPage(<EmployeesPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="roles.view" />,
                children: [
                  {
                    path: '/access/roles',
                    element: lazyPage(<RolesPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="audit.view" />,
                children: [
                  {
                    path: '/system/audit',
                    element: lazyPage(<AuditPage />),
                  },
                ],
              },
              {
                element: <RequirePermission code="promotions.manage" />,
                children: [
                  {
                    path: '/marketing/promotions',
                    element: lazyPage(<PromotionsPage />),
                  },
                  {
                    path: '/marketing/banners',
                    element: lazyPage(<BannersPage />),
                  },
                ],
              },
              { path: '*', element: lazyPage(<NotFoundPage />) },
            ],
          },
        ],
      },
    ],
  },
]);
