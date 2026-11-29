import LocationOnRoundedIcon from '@mui/icons-material/LocationOnRounded';
import LockRoundedIcon from '@mui/icons-material/LockRounded';
import { Button } from '@mui/material';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { Link } from 'react-router-dom';

import { ErrorState } from '@/components/ErrorState';
import { useCustomerSession } from '@/features/auth/useCustomerAuth';
import { AddressForm } from '@/features/checkout/AddressForm';
import { useCustomerAddress, useDeliveryZones } from '@/features/checkout/useCheckoutData';

export function AddressPage() {
  const { t } = useTranslation();
  const sessionQuery = useCustomerSession();
  const zonesQuery = useDeliveryZones();
  const addressQuery = useCustomerAddress(Boolean(sessionQuery.data));

  if (
    sessionQuery.isPending ||
    zonesQuery.isPending ||
    (Boolean(sessionQuery.data) && addressQuery.isPending)
  ) {
    return (
      <div className="site-container page-content address-page" aria-busy="true">
        <Skeleton height={90} borderRadius={22} />
        <Skeleton height={650} borderRadius={22} />
      </div>
    );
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
  if (!sessionQuery.data) {
    return (
      <div className="site-container page-content">
        <div className="empty-state checkout-gate">
          <span className="empty-state__icon">
            <LockRoundedIcon />
          </span>
          <h1>{t('address.loginTitle')}</h1>
          <p>{t('address.loginDescription')}</p>
          <Button component={Link} to="/login?returnTo=%2Faccount%2Faddress" variant="contained">
            {t('auth.login')}
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="site-container page-content address-page">
      <header className="page-heading page-heading--simple">
        <div>
          <p className="page-kicker">Royal Market</p>
          <h1>{t('address.pageTitle')}</h1>
          <p>{t('address.pageDescription')}</p>
        </div>
        <span className="page-heading__icon">
          <LocationOnRoundedIcon />
        </span>
      </header>
      <section className="checkout-card checkout-address-card">
        <AddressForm
          key={addressQuery.data?.id ?? 'new-address'}
          initialAddress={addressQuery.data ?? null}
          zones={zonesQuery.data ?? []}
        />
      </section>
    </div>
  );
}
