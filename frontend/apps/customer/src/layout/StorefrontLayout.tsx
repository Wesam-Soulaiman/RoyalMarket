import AccountCircleRoundedIcon from '@mui/icons-material/AccountCircleRounded';
import GridViewRoundedIcon from '@mui/icons-material/GridViewRounded';
import HomeRoundedIcon from '@mui/icons-material/HomeRounded';
import LanguageRoundedIcon from '@mui/icons-material/LanguageRounded';
import LocalOfferRoundedIcon from '@mui/icons-material/LocalOfferRounded';
import LocationOnRoundedIcon from '@mui/icons-material/LocationOnRounded';
import NotificationsNoneRoundedIcon from '@mui/icons-material/NotificationsNoneRounded';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import ShoppingBagRoundedIcon from '@mui/icons-material/ShoppingBagRounded';
import { Badge, IconButton, Tooltip } from '@mui/material';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';

import { BrandLogo } from '@/components/BrandLogo';
import { cartItemCount, useShopStore } from '@/store/shopStore';

export function StorefrontLayout() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const count = useShopStore((state) => cartItemCount(state.cart));

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const query = search.trim();
    void navigate(query ? `/products?search=${encodeURIComponent(query)}` : '/products');
  };
  const toggleLanguage = () => {
    void i18n.changeLanguage(i18n.resolvedLanguage === 'en' ? 'ar' : 'en');
  };

  return (
    <div className="storefront-shell">
      <header className="storefront-header">
        <div className="site-container storefront-header__main">
          <BrandLogo />
          <div className="delivery-location">
            <span className="delivery-location__icon">
              <LocationOnRoundedIcon />
            </span>
            <span>
              <small>{t('header.delivery')}</small>
              <strong>{t('header.deliveryArea')}</strong>
            </span>
          </div>
          <form className="header-search" role="search" onSubmit={submitSearch}>
            <SearchRoundedIcon />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t('header.search')}
              aria-label={t('header.search')}
            />
          </form>
          <div className="header-actions">
            <Tooltip title={t('header.language')}>
              <IconButton onClick={toggleLanguage} aria-label={t('header.language')}>
                <LanguageRoundedIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title={t('header.notifications')}>
              <IconButton
                onClick={() => void navigate('/account#push-notifications')}
                aria-label={t('header.notifications')}
              >
                <NotificationsNoneRoundedIcon />
              </IconButton>
            </Tooltip>
            <Tooltip title={t('nav.cart')}>
              <IconButton onClick={() => void navigate('/cart')} aria-label={t('nav.cart')}>
                <Badge badgeContent={count} color="secondary" max={99}>
                  <ShoppingBagRoundedIcon />
                </Badge>
              </IconButton>
            </Tooltip>
          </div>
        </div>
        <nav className="site-container desktop-nav" aria-label="primary navigation">
          <NavLink to="/" end>
            {t('nav.home')}
          </NavLink>
          <NavLink to="/products">{t('nav.products')}</NavLink>
          <NavLink to="/products?offers=true">{t('nav.offers')}</NavLink>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
      <nav className="mobile-nav" aria-label="mobile navigation">
        <NavLink to="/" end>
          <HomeRoundedIcon />
          <span>{t('nav.home')}</span>
        </NavLink>
        <NavLink to="/products">
          <GridViewRoundedIcon />
          <span>{t('nav.products')}</span>
        </NavLink>
        <NavLink to="/cart">
          <span className="mobile-nav__cart">
            <Badge badgeContent={count} color="error" max={99}>
              <ShoppingBagRoundedIcon />
            </Badge>
          </span>
          <span>{t('nav.cart')}</span>
        </NavLink>
        <NavLink to="/products?offers=true">
          <LocalOfferRoundedIcon />
          <span>{t('nav.offers')}</span>
        </NavLink>
        <NavLink to="/account">
          <AccountCircleRoundedIcon />
          <span>{t('nav.account')}</span>
        </NavLink>
      </nav>
    </div>
  );
}
