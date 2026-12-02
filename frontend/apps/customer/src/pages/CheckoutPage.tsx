import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import ConfirmationNumberOutlinedIcon from '@mui/icons-material/ConfirmationNumberOutlined';
import EditLocationAltRoundedIcon from '@mui/icons-material/EditLocationAltRounded';
import LockRoundedIcon from '@mui/icons-material/LockRounded';
import PaymentsOutlinedIcon from '@mui/icons-material/PaymentsOutlined';
import ShoppingBagOutlinedIcon from '@mui/icons-material/ShoppingBagOutlined';
import { Alert, Button, Chip, CircularProgress, TextField } from '@mui/material';
import {
  normalizeApiError,
  storefrontApi,
  type CustomerAddress,
  type StorefrontDeliveryZone,
  type StorefrontOrder,
} from '@royalmarket/api-client';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { Link } from 'react-router-dom';

import { storefrontSlug } from '@/app/config';
import { ErrorState } from '@/components/ErrorState';
import { AddressForm } from '@/features/checkout/AddressForm';
import { calculateCheckoutTotals } from '@/features/checkout/checkout';
import { useCustomerAddress, useDeliveryZones } from '@/features/checkout/useCheckoutData';
import { useCustomerSession } from '@/features/auth/useCustomerAuth';
import { useShopStore, type CartItem } from '@/store/shopStore';
import { formatPrice } from '@/utils/catalog';

type CheckoutStep = 'address' | 'review' | 'success';

export function CheckoutPage() {
  const sessionQuery = useCustomerSession();
  const zonesQuery = useDeliveryZones();
  const addressQuery = useCustomerAddress(Boolean(sessionQuery.data));
  const storedCart = useShopStore((state) => state.cart);
  const [cart] = useState(storedCart);

  if (
    sessionQuery.isPending ||
    zonesQuery.isPending ||
    (Boolean(sessionQuery.data) && addressQuery.isPending)
  ) {
    return <CheckoutSkeleton />;
  }
  if (sessionQuery.isError || zonesQuery.isError || addressQuery.isError) {
    return (
      <div className="site-container page-content">
        <ErrorState
          onRetry={() => {
            void sessionQuery.refetch();
            void zonesQuery.refetch();
            void addressQuery.refetch();
          }}
        />
      </div>
    );
  }
  if (!sessionQuery.data) return <CheckoutLoginGate />;
  if (!cart.length) return <CheckoutEmpty />;

  return (
    <CheckoutFlow
      key={addressQuery.data?.id ?? 'new-address'}
      initialAddress={addressQuery.data ?? null}
      zones={zonesQuery.data ?? []}
      cart={cart}
    />
  );
}

function CheckoutFlow({
  initialAddress,
  zones,
  cart,
}: {
  initialAddress: CustomerAddress | null;
  zones: StorefrontDeliveryZone[];
  cart: CartItem[];
}) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const clearCart = useShopStore((state) => state.clearCart);
  const [step, setStep] = useState<CheckoutStep>(initialAddress ? 'review' : 'address');
  const [address, setAddress] = useState(initialAddress);
  const [notes, setNotes] = useState('');
  const [couponDraft, setCouponDraft] = useState('');
  const [appliedCoupon, setAppliedCoupon] = useState('');
  const [checkoutKey] = useState(() => crypto.randomUUID());
  const [completedOrder, setCompletedOrder] = useState<StorefrontOrder | null>(null);
  const zone = zones.find((candidate) => candidate.id === address?.delivery_zone_id);
  const localTotals = calculateCheckoutTotals(cart, zone);
  const quoteQuery = useQuery({
    queryKey: [
      'checkout-quote',
      storefrontSlug,
      address?.id,
      appliedCoupon,
      cart.map((item) => `${item.variantId}:${item.quantity}`).join('|'),
    ],
    queryFn: () =>
      storefrontApi.quoteCheckout(storefrontSlug, {
        coupon_code: appliedCoupon,
        lines: cart.map((item) => ({
          variant_id: item.variantId,
          quantity: item.quantity.toFixed(3),
        })),
      }),
    enabled: Boolean(address && zone),
    retry: false,
  });
  const subtotal = quoteQuery.data ? Number(quoteQuery.data.subtotal_syp) : localTotals.subtotal;
  const deliveryFee = quoteQuery.data
    ? Number(quoteQuery.data.delivery_fee_syp)
    : localTotals.deliveryFee;
  const total = quoteQuery.data ? Number(quoteQuery.data.total_syp) : localTotals.total;
  const minimumRemaining = quoteQuery.data
    ? Number(quoteQuery.data.minimum_remaining_syp)
    : localTotals.minimumRemaining;
  const discount = quoteQuery.data ? Number(quoteQuery.data.discount_syp) : 0;

  const orderMutation = useMutation({
    mutationFn: () =>
      storefrontApi.createCustomerOrder(storefrontSlug, {
        idempotency_key: checkoutKey,
        notes: notes.trim(),
        coupon_code: appliedCoupon,
        lines: cart.map((item) => ({
          variant_id: item.variantId,
          quantity: item.quantity.toFixed(3),
        })),
      }),
    onSuccess: (order) => {
      setCompletedOrder(order);
      clearCart();
      setStep('success');
    },
  });

  const apiError = orderMutation.error ? normalizeApiError(orderMutation.error) : null;
  const quoteError = quoteQuery.error ? normalizeApiError(quoteQuery.error) : null;
  const checkoutError = apiError
    ? apiError.fields.subtotal_syp?.length
      ? t('checkout.minimumNotMetServer')
      : apiError.fields.lines?.length || apiError.fields.reserved?.length
        ? t('checkout.productsChanged')
        : apiError.fields.customer?.length
          ? t('checkout.addressRequired')
          : t('checkout.createFailed')
    : null;
  const couponError = quoteError
    ? quoteError.fields.coupon_code?.[0] || t('checkout.couponInvalid')
    : null;

  return (
    <div className="site-container page-content checkout-page">
      <header className="checkout-header">
        <div>
          <p className="page-kicker">Royal Market</p>
          <h1>{t('checkout.title')}</h1>
          <p>{t('checkout.description')}</p>
        </div>
        {step !== 'success' && (
          <ol className="checkout-steps" aria-label={t('checkout.stepsLabel')}>
            <li className={step === 'address' ? 'active' : 'done'}>
              <span>1</span>
              {t('checkout.addressStep')}
            </li>
            <li className={step === 'review' ? 'active' : ''}>
              <span>2</span>
              {t('checkout.reviewStep')}
            </li>
          </ol>
        )}
      </header>

      {step === 'address' && (
        <section className="checkout-card checkout-address-card">
          <AddressForm
            initialAddress={address}
            zones={zones}
            onSaved={(savedAddress) => {
              setAddress(savedAddress);
              setStep('review');
            }}
          />
        </section>
      )}

      {step === 'review' && address && zone && (
        <div className="checkout-layout">
          <div className="checkout-main">
            <section className="checkout-card checkout-delivery-summary">
              <header>
                <div>
                  <h2>{t('checkout.deliveryAddress')}</h2>
                  <p>{language === 'en' ? zone.name_en : zone.name_ar}</p>
                </div>
                <Button
                  startIcon={<EditLocationAltRoundedIcon />}
                  onClick={() => setStep('address')}
                >
                  {t('checkout.edit')}
                </Button>
              </header>
              <strong>{address.description}</strong>
              {address.floor_or_landmark && <span>{address.floor_or_landmark}</span>}
            </section>

            <section className="checkout-card checkout-products">
              <h2>{t('checkout.products', { count: cart.length })}</h2>
              <div>
                {cart.map((item) => (
                  <article key={item.variantId}>
                    <span className="checkout-product__quantity">{item.quantity}×</span>
                    <div>
                      <strong>{language === 'en' ? item.productNameEn : item.productNameAr}</strong>
                      <small>{language === 'en' ? item.variantNameEn : item.variantNameAr}</small>
                    </div>
                    <b>
                      {formatPrice(
                        String(Number(item.priceSyp ?? 0) * item.quantity),
                        'SYP',
                        language,
                      )}
                    </b>
                  </article>
                ))}
              </div>
            </section>

            <section className="checkout-card checkout-notes">
              <TextField
                fullWidth
                multiline
                minRows={3}
                label={t('checkout.notes')}
                placeholder={t('checkout.notesPlaceholder')}
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                slotProps={{ htmlInput: { maxLength: 1000 } }}
              />
            </section>
          </div>

          <aside className="checkout-card checkout-total-card">
            <h2>{t('checkout.summary')}</h2>
            <div className="checkout-coupon">
              <TextField
                fullWidth
                size="small"
                label={t('checkout.coupon')}
                placeholder={t('checkout.couponPlaceholder')}
                value={couponDraft}
                error={Boolean(couponError)}
                helperText={couponError}
                onChange={(event) => setCouponDraft(event.target.value.toUpperCase())}
                slotProps={{
                  input: {
                    startAdornment: <ConfirmationNumberOutlinedIcon fontSize="small" />,
                  },
                }}
              />
              {appliedCoupon ? (
                <Button
                  color="inherit"
                  onClick={() => {
                    setCouponDraft('');
                    setAppliedCoupon('');
                  }}
                >
                  {t('checkout.couponRemove')}
                </Button>
              ) : (
                <Button
                  variant="outlined"
                  disabled={!couponDraft.trim() || quoteQuery.isFetching}
                  onClick={() => setAppliedCoupon(couponDraft.trim().toUpperCase())}
                >
                  {t('checkout.couponApply')}
                </Button>
              )}
            </div>
            {quoteQuery.data?.applications.length ? (
              <div className="checkout-applied-discounts">
                {quoteQuery.data.applications.map((application) => (
                  <Chip
                    key={`${application.source_type}-${application.source_id ?? 'manual'}`}
                    color="success"
                    variant="outlined"
                    label={`${language === 'en' ? application.name_en : application.name_ar} · -${formatPrice(application.amount_syp, 'SYP', language)}`}
                  />
                ))}
              </div>
            ) : null}
            <div>
              <span>{t('checkout.subtotal')}</span>
              <strong>{formatPrice(String(subtotal), 'SYP', language)}</strong>
            </div>
            {discount > 0 ? (
              <div className="checkout-total-card__discount">
                <span>{t('checkout.discount')}</span>
                <strong>-{formatPrice(String(discount), 'SYP', language)}</strong>
              </div>
            ) : null}
            <div>
              <span>{t('checkout.deliveryFee')}</span>
              <strong>
                {deliveryFee === 0
                  ? t('checkout.free')
                  : formatPrice(String(deliveryFee), 'SYP', language)}
              </strong>
            </div>
            <div className="checkout-total-card__grand">
              <span>{t('checkout.total')}</span>
              <strong>{formatPrice(String(total), 'SYP', language)}</strong>
            </div>
            <div className="checkout-payment-method">
              <PaymentsOutlinedIcon />
              <span>
                <strong>{t('checkout.cash')}</strong>
                <small>{t('checkout.cashDescription')}</small>
              </span>
            </div>
            {minimumRemaining > 0 && (
              <Alert severity="warning">
                {t('checkout.minimumRemaining', {
                  amount: formatPrice(String(minimumRemaining), 'SYP', language),
                })}
              </Alert>
            )}
            {checkoutError && <Alert severity="error">{checkoutError}</Alert>}
            <Button
              variant="contained"
              size="large"
              fullWidth
              disabled={
                minimumRemaining > 0 ||
                orderMutation.isPending ||
                quoteQuery.isFetching ||
                quoteQuery.isError
              }
              onClick={() => orderMutation.mutate()}
            >
              {orderMutation.isPending ? (
                <CircularProgress size={23} color="inherit" />
              ) : (
                t('checkout.confirm')
              )}
            </Button>
            <p className="checkout-secure-note">
              <LockRoundedIcon /> {t('checkout.secure')}
            </p>
          </aside>
        </div>
      )}

      {step === 'review' && (!address || !zone) && (
        <Alert
          severity="warning"
          action={<Button onClick={() => setStep('address')}>{t('checkout.edit')}</Button>}
        >
          {t('checkout.addressRequired')}
        </Alert>
      )}

      {step === 'success' && completedOrder && (
        <section className="checkout-success" data-testid="checkout-success">
          <span>
            <CheckCircleRoundedIcon />
          </span>
          <p className="page-kicker">{t('checkout.successEyebrow')}</p>
          <h1>{t('checkout.successTitle')}</h1>
          <p>{t('checkout.successDescription')}</p>
          <div className="checkout-success__receipt">
            <span>{t('checkout.orderNumber')}</span>
            <strong dir="ltr">{completedOrder.order_number}</strong>
            <span>{t('checkout.total')}</span>
            <strong>
              {formatPrice(
                completedOrder.final_total_syp ?? completedOrder.total_syp,
                'SYP',
                language,
              )}
            </strong>
          </div>
          <div className="checkout-success__actions">
            <Button
              component={Link}
              to={`/account/orders/${completedOrder.id}`}
              variant="contained"
              size="large"
            >
              {t('checkout.trackOrder')}
            </Button>
            <Button component={Link} to="/" variant="outlined" size="large">
              {t('common.backHome')}
            </Button>
          </div>
        </section>
      )}
    </div>
  );
}

function CheckoutLoginGate() {
  const { t } = useTranslation();
  return (
    <div className="site-container page-content">
      <div className="empty-state checkout-gate">
        <span className="empty-state__icon">
          <LockRoundedIcon />
        </span>
        <h1>{t('checkout.loginTitle')}</h1>
        <p>{t('checkout.loginDescription')}</p>
        <Button component={Link} to="/login?returnTo=%2Fcheckout" variant="contained">
          {t('auth.login')}
        </Button>
      </div>
    </div>
  );
}

function CheckoutEmpty() {
  const { t } = useTranslation();
  return (
    <div className="site-container page-content">
      <div className="empty-state checkout-gate">
        <span className="empty-state__icon">
          <ShoppingBagOutlinedIcon />
        </span>
        <h1>{t('cart.empty')}</h1>
        <p>{t('cart.emptyHint')}</p>
        <Button component={Link} to="/products" variant="contained">
          {t('cart.continue')}
        </Button>
      </div>
    </div>
  );
}

function CheckoutSkeleton() {
  return (
    <div className="site-container page-content checkout-page" aria-busy="true">
      <Skeleton height={100} borderRadius={22} />
      <div className="checkout-layout">
        <Skeleton height={480} borderRadius={22} />
        <Skeleton height={390} borderRadius={22} />
      </div>
    </div>
  );
}
