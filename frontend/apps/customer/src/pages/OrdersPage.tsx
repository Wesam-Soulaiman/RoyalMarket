import LockRoundedIcon from '@mui/icons-material/LockRounded';
import ReceiptLongRoundedIcon from '@mui/icons-material/ReceiptLongRounded';
import ShoppingBagOutlinedIcon from '@mui/icons-material/ShoppingBagOutlined';
import { Button, Chip } from '@mui/material';
import { storefrontApi } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { Link } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { ErrorState } from '@/components/ErrorState';
import { useCustomerSession } from '@/features/auth/useCustomerAuth';
import { formatPrice } from '@/utils/catalog';

export function OrdersPage() {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const [page, setPage] = useState(1);
  const sessionQuery = useCustomerSession();
  const ordersQuery = useQuery({
    queryKey: storefrontQueryKeys.customerOrders(page),
    queryFn: () => storefrontApi.getCustomerOrders(storefrontSlug, { page, page_size: 10 }),
    enabled: Boolean(sessionQuery.data),
    retry: false,
  });

  if (sessionQuery.isPending || (Boolean(sessionQuery.data) && ordersQuery.isPending)) {
    return <OrdersSkeleton />;
  }
  if (sessionQuery.isError || ordersQuery.isError) {
    return (
      <div className="site-container page-content">
        <ErrorState
          onRetry={() => {
            void sessionQuery.refetch();
            void ordersQuery.refetch();
          }}
        />
      </div>
    );
  }
  if (!sessionQuery.data) {
    return (
      <div className="site-container page-content">
        <div className="empty-state checkout-gate">
          <span className="empty-state__icon">
            <LockRoundedIcon />
          </span>
          <h1>{t('orders.loginTitle')}</h1>
          <p>{t('orders.loginDescription')}</p>
          <Button component={Link} to="/login?returnTo=%2Faccount%2Forders" variant="contained">
            {t('auth.login')}
          </Button>
        </div>
      </div>
    );
  }

  const orders = ordersQuery.data?.results ?? [];
  return (
    <div className="site-container page-content orders-page">
      <header className="page-heading page-heading--simple">
        <div>
          <p className="page-kicker">Royal Market</p>
          <h1>{t('orders.title')}</h1>
          <p>{t('orders.description')}</p>
        </div>
      </header>

      {!orders.length ? (
        <div className="empty-state">
          <span className="empty-state__icon">
            <ShoppingBagOutlinedIcon />
          </span>
          <h2>{t('orders.empty')}</h2>
          <p>{t('orders.emptyDescription')}</p>
          <Button component={Link} to="/products" variant="contained">
            {t('orders.shop')}
          </Button>
        </div>
      ) : (
        <div className="customer-orders-list">
          {orders.map((order) => {
            const total = order.final_total_syp ?? order.total_syp;
            return (
              <article className="customer-order-card" key={order.id}>
                <header>
                  <span className="customer-order-card__icon">
                    <ReceiptLongRoundedIcon />
                  </span>
                  <div>
                    <strong dir="ltr">{order.order_number}</strong>
                    <small>
                      {new Intl.DateTimeFormat(language === 'en' ? 'en' : 'ar-SY', {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      }).format(new Date(order.created_at))}
                    </small>
                  </div>
                  <Chip
                    className={`order-status order-status--${order.status}`}
                    label={t(`orders.status.${order.status}`)}
                    size="small"
                  />
                </header>
                <div className="customer-order-card__items">
                  {order.lines.slice(0, 3).map((line) => (
                    <span key={line.id}>
                      {line.requested_quantity}×{' '}
                      {language === 'en' ? line.product_name_en : line.product_name_ar}
                    </span>
                  ))}
                  {order.lines.length > 3 && (
                    <span>{t('orders.moreItems', { count: order.lines.length - 3 })}</span>
                  )}
                </div>
                <footer>
                  <span>
                    {language === 'en' ? order.delivery_zone_name_en : order.delivery_zone_name_ar}
                  </span>
                  <div>
                    <strong>{formatPrice(total, 'SYP', language)}</strong>
                    <Button
                      component={Link}
                      to={`/account/orders/${order.id}`}
                      size="small"
                      variant="text"
                    >
                      {t('orders.viewDetails')}
                    </Button>
                  </div>
                </footer>
              </article>
            );
          })}
        </div>
      )}

      {(ordersQuery.data?.next || ordersQuery.data?.previous) && (
        <div className="pagination-bar">
          <Button
            variant="outlined"
            disabled={!ordersQuery.data.previous}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
          >
            {t('catalog.previous')}
          </Button>
          <span>{t('catalog.page', { page })}</span>
          <Button
            variant="outlined"
            disabled={!ordersQuery.data.next}
            onClick={() => setPage((current) => current + 1)}
          >
            {t('catalog.next')}
          </Button>
        </div>
      )}
    </div>
  );
}

function OrdersSkeleton() {
  return (
    <div className="site-container page-content orders-page" aria-busy="true">
      <Skeleton height={95} borderRadius={22} />
      {Array.from({ length: 3 }, (_, index) => (
        <Skeleton key={index} height={190} borderRadius={20} />
      ))}
    </div>
  );
}
