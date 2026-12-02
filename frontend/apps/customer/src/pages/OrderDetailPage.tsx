import CheckRoundedIcon from '@mui/icons-material/CheckRounded';
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined';
import LocalShippingOutlinedIcon from '@mui/icons-material/LocalShippingOutlined';
import LockRoundedIcon from '@mui/icons-material/LockRounded';
import PaymentsOutlinedIcon from '@mui/icons-material/PaymentsOutlined';
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined';
import ReceiptLongRoundedIcon from '@mui/icons-material/ReceiptLongRounded';
import RefreshRoundedIcon from '@mui/icons-material/RefreshRounded';
import ScheduleRoundedIcon from '@mui/icons-material/ScheduleRounded';
import { Alert, Button, Chip, CircularProgress } from '@mui/material';
import { storefrontApi, type StorefrontOrder } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { Link, useParams } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { ErrorState } from '@/components/ErrorState';
import { useCustomerSession } from '@/features/auth/useCustomerAuth';
import {
  getReachedTrackingIndex,
  isProblemOrderStatus,
  isTerminalOrderStatus,
  trackingStatuses,
} from '@/features/orders/orderTracking';
import { formatPrice } from '@/utils/catalog';

export function OrderDetailPage() {
  const { t, i18n } = useTranslation();
  const { orderId } = useParams();
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const sessionQuery = useCustomerSession();
  const orderQuery = useQuery({
    queryKey: storefrontQueryKeys.customerOrder(orderId ?? ''),
    queryFn: () => storefrontApi.getCustomerOrder(storefrontSlug, orderId ?? ''),
    enabled: Boolean(sessionQuery.data && orderId),
    retry: false,
    staleTime: 5_000,
    refetchOnWindowFocus: true,
    refetchInterval: (query) => {
      const order = query.state.data;
      return order && !isTerminalOrderStatus(order.status) ? 15_000 : false;
    },
  });

  if (sessionQuery.isPending || (Boolean(sessionQuery.data) && orderQuery.isPending)) {
    return <OrderDetailSkeleton />;
  }
  if (sessionQuery.isError || orderQuery.isError || !orderId) {
    return (
      <div className="site-container page-content">
        <ErrorState
          onRetry={() => {
            void sessionQuery.refetch();
            void orderQuery.refetch();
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
          <Button
            component={Link}
            to={`/login?returnTo=${encodeURIComponent(`/account/orders/${orderId}`)}`}
            variant="contained"
          >
            {t('auth.login')}
          </Button>
        </div>
      </div>
    );
  }
  if (!orderQuery.data) return null;

  return (
    <OrderDetail
      order={orderQuery.data}
      language={language}
      isRefreshing={orderQuery.isFetching}
      onRefresh={() => void orderQuery.refetch()}
    />
  );
}

function OrderDetail({
  order,
  language,
  isRefreshing,
  onRefresh,
}: {
  order: StorefrontOrder;
  language: 'ar' | 'en';
  isRefreshing: boolean;
  onRefresh: () => void;
}) {
  const { t } = useTranslation();
  const locale = language === 'en' ? 'en' : 'ar-SY';
  const formatDate = (value: string) =>
    new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(
      new Date(value),
    );
  const progressIndex = getReachedTrackingIndex(order.status, order.status_events);
  const currentStageIndex = trackingStatuses.indexOf(
    order.status as (typeof trackingStatuses)[number],
  );
  const hasNormalCurrent = currentStageIndex >= 0;
  const isProblem = isProblemOrderStatus(order.status);
  const isLive = !isTerminalOrderStatus(order.status);
  const latestReason =
    order.rejection_reason ||
    order.cancellation_reason ||
    [...order.status_events].reverse().find((event) => event.reason)?.reason ||
    '';
  const subtotal = order.final_subtotal_syp ?? order.subtotal_syp;
  const discount = order.final_discount_syp ?? order.discount_syp;
  const deliveryFee = order.final_delivery_fee_syp ?? order.delivery_fee_syp;
  const total = order.final_total_syp ?? order.total_syp;

  return (
    <div className="site-container page-content order-detail-page">
      <Button component={Link} to="/account/orders" className="order-detail-back">
        {t('orders.backToOrders')}
      </Button>

      <header className="order-detail-hero">
        <div className="order-detail-hero__icon">
          <ReceiptLongRoundedIcon />
        </div>
        <div className="order-detail-hero__copy">
          <p className="page-kicker">{t('orders.detailEyebrow')}</p>
          <h1 dir="ltr">{order.order_number}</h1>
          <p>{t('orders.createdAt', { date: formatDate(order.created_at) })}</p>
        </div>
        <div className="order-detail-hero__status">
          <Chip
            className={`order-status order-status--${order.status}`}
            label={t(`orders.status.${order.status}`)}
          />
          <Button
            variant="outlined"
            size="small"
            startIcon={
              isRefreshing ? <CircularProgress color="inherit" size={16} /> : <RefreshRoundedIcon />
            }
            disabled={isRefreshing}
            onClick={onRefresh}
          >
            {t('orders.refresh')}
          </Button>
        </div>
      </header>

      {isProblem && (
        <Alert severity="error" className="order-detail-alert">
          <strong>{t(`orders.status.${order.status}`)}</strong>
          <span>{latestReason || t('orders.problemWithoutReason')}</span>
        </Alert>
      )}
      {order.status === 'partially_returned' || order.status === 'returned' ? (
        <Alert severity="warning" className="order-detail-alert">
          <strong>{t(`orders.status.${order.status}`)}</strong>
          <span>{latestReason || t('orders.returnedDescription')}</span>
        </Alert>
      ) : null}

      <section className="order-tracking-card">
        <header>
          <div>
            <h2>{t('orders.trackingTitle')}</h2>
            <p>{isLive ? t('orders.autoRefresh') : t('orders.trackingComplete')}</p>
          </div>
          {isLive && <span className="order-live-indicator">{t('orders.live')}</span>}
        </header>
        <ol className="order-tracking-steps">
          {trackingStatuses.map((status, index) => {
            const isCurrent = hasNormalCurrent && status === order.status;
            const isComplete = hasNormalCurrent ? index < progressIndex : index <= progressIndex;
            const reachedEvent = order.status_events.find((event) => event.to_status === status);
            const reachedAt = status === 'new' ? order.created_at : reachedEvent?.created_at;
            return (
              <li
                key={status}
                className={isCurrent ? 'current' : isComplete ? 'complete' : 'pending'}
                aria-current={isCurrent ? 'step' : undefined}
              >
                <span className="order-tracking-steps__marker">
                  {isComplete ? <CheckRoundedIcon /> : index + 1}
                </span>
                <div>
                  <strong>{t(`orders.tracking.${status}.title`)}</strong>
                  <small>{t(`orders.tracking.${status}.description`)}</small>
                  {reachedAt && <time dateTime={reachedAt}>{formatDate(reachedAt)}</time>}
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <div className="order-detail-layout">
        <main className="order-detail-main">
          <section className="order-detail-card order-detail-products">
            <header>
              <Inventory2OutlinedIcon />
              <div>
                <h2>{t('orders.orderProducts')}</h2>
                <p>{t('orders.productCount', { count: order.lines.length })}</p>
              </div>
            </header>
            <div className="order-detail-products__list">
              {order.lines.map((line) => {
                const requested = Number(line.requested_quantity);
                const fulfilled = line.fulfilled_quantity
                  ? Number(line.fulfilled_quantity)
                  : requested;
                const wasAdjusted = line.is_removed || fulfilled !== requested;
                return (
                  <article key={line.id} className={line.is_removed ? 'removed' : undefined}>
                    <span className="order-line-quantity">{fulfilled}×</span>
                    <div>
                      <strong>
                        {language === 'en' ? line.product_name_en : line.product_name_ar}
                      </strong>
                      <small>
                        {language === 'en' ? line.variant_name_en : line.variant_name_ar}
                      </small>
                      {wasAdjusted && (
                        <em>
                          {line.is_removed
                            ? t('orders.removedProduct')
                            : t('orders.adjustedQuantity', { requested })}
                          {line.adjustment_reason ? ` — ${line.adjustment_reason}` : ''}
                        </em>
                      )}
                    </div>
                    <b>
                      {formatPrice(
                        line.final_line_total_syp ?? line.line_total_syp,
                        'SYP',
                        language,
                      )}
                    </b>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="order-detail-card order-history-card">
            <header>
              <ScheduleRoundedIcon />
              <div>
                <h2>{t('orders.historyTitle')}</h2>
                <p>{t('orders.historyDescription')}</p>
              </div>
            </header>
            <ol>
              {order.status_events.map((event) => (
                <li key={event.id}>
                  <span />
                  <div>
                    <strong>{t(`orders.status.${event.to_status}`)}</strong>
                    {event.reason && <p>{event.reason}</p>}
                    <time dateTime={event.created_at}>{formatDate(event.created_at)}</time>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </main>

        <aside className="order-detail-aside">
          <section className="order-detail-card order-payment-card">
            <header>
              <PaymentsOutlinedIcon />
              <h2>{t('orders.paymentSummary')}</h2>
            </header>
            <dl>
              <div>
                <dt>{t('checkout.subtotal')}</dt>
                <dd>{formatPrice(subtotal, 'SYP', language)}</dd>
              </div>
              <div>
                <dt>{t('orders.discount')}</dt>
                <dd>{formatPrice(discount, 'SYP', language)}</dd>
              </div>
              {order.discounts.map((item) => (
                <div key={item.id}>
                  <dt>
                    {language === 'en' ? item.source_name_en : item.source_name_ar}
                    {item.code ? ` (${item.code})` : ''}
                  </dt>
                  <dd>-{formatPrice(item.final_amount_syp ?? item.amount_syp, 'SYP', language)}</dd>
                </div>
              ))}
              <div>
                <dt>{t('checkout.deliveryFee')}</dt>
                <dd>{formatPrice(deliveryFee, 'SYP', language)}</dd>
              </div>
              <div className="total">
                <dt>{t('checkout.total')}</dt>
                <dd>{formatPrice(total, 'SYP', language)}</dd>
              </div>
            </dl>
            <p>{t('checkout.cash')}</p>
          </section>

          <section className="order-detail-card order-address-card">
            <header>
              <PlaceOutlinedIcon />
              <h2>{t('orders.deliveryAddress')}</h2>
            </header>
            <strong>
              {language === 'en' ? order.delivery_zone_name_en : order.delivery_zone_name_ar}
            </strong>
            <p>{order.address_description}</p>
            {order.address_floor_or_landmark && <small>{order.address_floor_or_landmark}</small>}
          </section>

          {order.notes && (
            <section className="order-detail-card order-notes-card">
              <h2>{t('orders.notes')}</h2>
              <p>{order.notes}</p>
            </section>
          )}

          {order.invoice && (
            <section className="order-detail-card order-invoice-card">
              <header>
                <LocalShippingOutlinedIcon />
                <h2>{t('orders.invoice')}</h2>
              </header>
              <strong dir="ltr">{order.invoice.invoice_number}</strong>
              <span>{t(`orders.invoiceStatus.${order.invoice.status}`)}</span>
              <b>{formatPrice(order.invoice.total_syp, 'SYP', language)}</b>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}

function OrderDetailSkeleton() {
  return (
    <div className="site-container page-content order-detail-page" aria-busy="true">
      <Skeleton width={150} height={38} borderRadius={12} />
      <Skeleton height={150} borderRadius={24} />
      <Skeleton height={260} borderRadius={24} />
      <div className="order-detail-layout">
        <Skeleton height={480} borderRadius={24} />
        <Skeleton height={390} borderRadius={24} />
      </div>
    </div>
  );
}
