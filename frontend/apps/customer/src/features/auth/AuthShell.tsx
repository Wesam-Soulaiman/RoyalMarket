import ArrowBackRoundedIcon from '@mui/icons-material/ArrowBackRounded';
import LanguageRoundedIcon from '@mui/icons-material/LanguageRounded';
import LocalShippingRoundedIcon from '@mui/icons-material/LocalShippingRounded';
import SecurityRoundedIcon from '@mui/icons-material/SecurityRounded';
import ShoppingBasketRoundedIcon from '@mui/icons-material/ShoppingBasketRounded';
import { IconButton, Tooltip } from '@mui/material';
import type { PropsWithChildren, ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { BrandLogo } from '@/components/BrandLogo';

interface AuthShellProps extends PropsWithChildren {
  title: string;
  subtitle: string;
  footer?: ReactNode;
}

export function AuthShell({ title, subtitle, footer, children }: AuthShellProps) {
  const { t, i18n } = useTranslation();
  const isEnglish = i18n.resolvedLanguage === 'en';

  return (
    <main className="customer-auth-shell">
      <div className="customer-auth-shell__bar">
        <BrandLogo />
        <div className="customer-auth-shell__actions">
          <Tooltip title={t('header.language')}>
            <IconButton
              onClick={() => void i18n.changeLanguage(isEnglish ? 'ar' : 'en')}
              aria-label={t('header.language')}
            >
              <LanguageRoundedIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title={t('auth.backToStore')}>
            <IconButton component={Link} to="/" aria-label={t('auth.backToStore')}>
              <ArrowBackRoundedIcon />
            </IconButton>
          </Tooltip>
        </div>
      </div>

      <div className="customer-auth-shell__content">
        <section className="customer-auth-showcase" aria-hidden="true">
          <div className="customer-auth-showcase__badge">
            <ShoppingBasketRoundedIcon />
          </div>
          <p className="page-kicker">{t('auth.showcaseEyebrow')}</p>
          <h2>{t('auth.showcaseTitle')}</h2>
          <p>{t('auth.showcaseDescription')}</p>
          <div className="customer-auth-showcase__benefits">
            <span>
              <LocalShippingRoundedIcon />
              {t('hero.fast')}
            </span>
            <span>
              <SecurityRoundedIcon />
              {t('auth.secureAccount')}
            </span>
          </div>
        </section>

        <section className="customer-auth-card">
          <header>
            <span className="customer-auth-card__mark">
              <ShoppingBasketRoundedIcon />
            </span>
            <h1>{title}</h1>
            <p>{subtitle}</p>
          </header>
          <div className="customer-auth-card__body">{children}</div>
          {footer && <footer>{footer}</footer>}
        </section>
      </div>
    </main>
  );
}
