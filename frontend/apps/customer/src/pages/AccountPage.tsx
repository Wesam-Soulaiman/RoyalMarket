import AccountCircleRoundedIcon from '@mui/icons-material/AccountCircleRounded';
import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import LockRoundedIcon from '@mui/icons-material/LockRounded';
import LogoutRoundedIcon from '@mui/icons-material/LogoutRounded';
import NotificationsActiveRoundedIcon from '@mui/icons-material/NotificationsActiveRounded';
import NotificationsOffRoundedIcon from '@mui/icons-material/NotificationsOffRounded';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import ShoppingBagRoundedIcon from '@mui/icons-material/ShoppingBagRounded';
import { Alert, Button, CircularProgress, Switch, TextField } from '@mui/material';
import { normalizeApiError } from '@royalmarket/api-client';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import Skeleton from 'react-loading-skeleton';
import { Link } from 'react-router-dom';

import { ErrorState } from '@/components/ErrorState';
import {
  useCustomerLogout,
  useCustomerSession,
  useUpdateCustomerAccount,
  type CustomerSession,
} from '@/features/auth/useCustomerAuth';
import { usePushNotifications } from '@/features/notifications/PushNotificationsContext';

export function AccountPage() {
  const { i18n } = useTranslation();
  const sessionQuery = useCustomerSession();

  if (sessionQuery.isPending) return <AccountSkeleton />;
  if (sessionQuery.isError) {
    return (
      <div className="site-container page-content">
        <ErrorState onRetry={() => void sessionQuery.refetch()} />
      </div>
    );
  }
  if (!sessionQuery.data) return <GuestAccount />;

  return <AuthenticatedAccount session={sessionQuery.data} language={i18n.resolvedLanguage} />;
}

function AuthenticatedAccount({
  session,
  language,
}: {
  session: CustomerSession;
  language: string | undefined;
}) {
  const { t } = useTranslation();
  const logoutMutation = useCustomerLogout();
  const updateMutation = useUpdateCustomerAccount();
  const pushNotifications = usePushNotifications();
  const { account } = session;
  const [fullName, setFullName] = useState(account.full_name);
  const [marketingEnabled, setMarketingEnabled] = useState(account.marketing_notifications_enabled);

  const saveProfile = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    updateMutation.mutate({
      full_name: fullName.trim(),
      preferred_language: language === 'en' ? 'en' : 'ar',
      marketing_notifications_enabled: marketingEnabled,
    });
  };
  const updateError = updateMutation.error ? normalizeApiError(updateMutation.error) : null;
  const pushBusy = ['checking', 'enabling'].includes(pushNotifications.status);

  const logout = async () => {
    if (pushNotifications.status === 'enabled') {
      try {
        await pushNotifications.disable();
      } catch {
        // The server also expires stale installations; logout must remain available.
      }
    }
    logoutMutation.mutate();
  };

  return (
    <div className="site-container page-content account-page">
      <section className="account-hero">
        <span className="account-hero__avatar">
          <AccountCircleRoundedIcon />
        </span>
        <div>
          <p className="page-kicker">{t('account.customerBadge')}</p>
          <h1>{account.full_name || t('account.welcome')}</h1>
          <p dir="ltr">{account.phone_number}</p>
        </div>
        <Button
          color="inherit"
          startIcon={<LogoutRoundedIcon />}
          disabled={logoutMutation.isPending}
          onClick={() => void logout()}
        >
          {t('account.logout')}
        </Button>
      </section>

      <div className="account-layout">
        <section className="account-panel">
          <header className="account-panel__header">
            <span>
              <AccountCircleRoundedIcon />
            </span>
            <div>
              <h2>{t('account.personalInfo')}</h2>
              <p>{t('account.personalInfoDescription')}</p>
            </div>
          </header>

          {updateMutation.isSuccess && (
            <Alert severity="success" icon={<CheckCircleRoundedIcon />}>
              {t('account.saved')}
            </Alert>
          )}
          {updateError && <Alert severity="error">{t('auth.genericError')}</Alert>}

          <form className="account-form" onSubmit={saveProfile}>
            <TextField
              fullWidth
              label={t('account.fullName')}
              value={fullName}
              onChange={(event) => {
                setFullName(event.target.value);
                updateMutation.reset();
              }}
              autoComplete="name"
              slotProps={{ htmlInput: { maxLength: 150 } }}
            />
            <TextField
              fullWidth
              disabled
              dir="ltr"
              label={t('account.phone')}
              value={account.phone_number}
              slotProps={{
                input: {
                  startAdornment: <PhoneIphoneRoundedIcon className="account-field-icon" />,
                },
              }}
            />
            <label className="account-notification-setting">
              <span>
                <NotificationsActiveRoundedIcon />
                <span>
                  <strong>{t('account.marketingNotifications')}</strong>
                  <small>{t('account.marketingNotificationsDescription')}</small>
                </span>
              </span>
              <Switch
                checked={marketingEnabled}
                onChange={(event) => {
                  setMarketingEnabled(event.target.checked);
                  updateMutation.reset();
                }}
              />
            </label>
            <section id="push-notifications" className="account-push-setting">
              <span className="account-push-setting__icon">
                {pushNotifications.status === 'enabled' ? (
                  <NotificationsActiveRoundedIcon />
                ) : (
                  <NotificationsOffRoundedIcon />
                )}
              </span>
              <span className="account-push-setting__copy">
                <strong>{t('push.title')}</strong>
                <small>{t('push.description')}</small>
                <em data-status={pushNotifications.status}>
                  {t(`push.status.${pushNotifications.status}`)}
                </em>
              </span>
              {pushNotifications.status === 'enabled' ? (
                <Button
                  variant="outlined"
                  color="inherit"
                  disabled={pushBusy}
                  onClick={() => void pushNotifications.disable()}
                >
                  {t('push.disable')}
                </Button>
              ) : (
                <Button
                  variant="contained"
                  disabled={
                    pushBusy ||
                    pushNotifications.status === 'unconfigured' ||
                    pushNotifications.status === 'unsupported' ||
                    pushNotifications.status === 'denied'
                  }
                  onClick={() => void pushNotifications.enable()}
                >
                  {pushBusy ? <CircularProgress size={20} color="inherit" /> : t('push.enable')}
                </Button>
              )}
              {pushNotifications.error ? (
                <Alert className="account-push-setting__error" severity="error">
                  {t('push.failed')}
                </Alert>
              ) : null}
            </section>
            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={updateMutation.isPending}
            >
              {updateMutation.isPending ? (
                <CircularProgress size={23} color="inherit" />
              ) : (
                t('account.save')
              )}
            </Button>
          </form>
        </section>

        <aside className="account-side-panel">
          <div>
            <span className="account-side-panel__icon teal">
              <ShoppingBagRoundedIcon />
            </span>
            <h2>{t('account.ordersTitle')}</h2>
            <p>{t('account.ordersDescription')}</p>
            <div className="account-side-panel__actions">
              <Button component={Link} to="/account/orders" variant="contained">
                {t('account.viewOrders')}
              </Button>
              <Button component={Link} to="/account/address" variant="outlined">
                {t('account.manageAddress')}
              </Button>
            </div>
          </div>
          <div className="account-security-note">
            <LockRoundedIcon />
            <span>
              <strong>{t('account.secureTitle')}</strong>
              <small>{t('account.secureDescription')}</small>
            </span>
          </div>
        </aside>
      </div>
    </div>
  );
}

function GuestAccount() {
  const { t } = useTranslation();
  return (
    <div className="site-container page-content guest-account-page">
      <section className="guest-account-card">
        <div className="guest-account-card__art">
          <span>
            <AccountCircleRoundedIcon />
          </span>
          <i />
          <i />
        </div>
        <div className="guest-account-card__copy">
          <p className="page-kicker">{t('account.customerBadge')}</p>
          <h1>{t('account.guestTitle')}</h1>
          <p>{t('account.guestDescription')}</p>
          <ul>
            <li>
              <CheckCircleRoundedIcon /> {t('account.benefitTracking')}
            </li>
            <li>
              <CheckCircleRoundedIcon /> {t('account.benefitHistory')}
            </li>
            <li>
              <CheckCircleRoundedIcon /> {t('account.benefitFastCheckout')}
            </li>
          </ul>
          <div className="guest-account-card__actions">
            <Button component={Link} to="/login" variant="contained" size="large">
              {t('auth.login')}
            </Button>
            <Button component={Link} to="/activate" variant="outlined" size="large">
              {t('auth.createAccount')}
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}

function AccountSkeleton() {
  return (
    <div className="site-container page-content account-page" aria-busy="true">
      <Skeleton height={150} borderRadius={24} />
      <div className="account-layout">
        <Skeleton height={480} borderRadius={24} />
        <Skeleton height={280} borderRadius={24} />
      </div>
    </div>
  );
}
