import AddRoundedIcon from '@mui/icons-material/AddRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import ImageNotSupportedRoundedIcon from '@mui/icons-material/ImageNotSupportedRounded';
import RemoveRoundedIcon from '@mui/icons-material/RemoveRounded';
import ShoppingBagOutlinedIcon from '@mui/icons-material/ShoppingBagOutlined';
import { Alert, Button, IconButton } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useShopStore } from '@/store/shopStore';
import { formatPrice } from '@/utils/catalog';

export function CartPage() {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? 'ar';
  const cart = useShopStore((state) => state.cart);
  const incrementItem = useShopStore((state) => state.incrementItem);
  const decrementItem = useShopStore((state) => state.decrementItem);
  const removeItem = useShopStore((state) => state.removeItem);
  const subtotal = cart.reduce(
    (sum, item) => sum + (item.priceSyp ? Number(item.priceSyp) * item.quantity : 0),
    0,
  );

  return (
    <div className="site-container page-content cart-page">
      <div className="page-heading page-heading--simple">
        <div>
          <span className="page-kicker">Royal Market</span>
          <h1>{t('cart.title')}</h1>
          <p>{t('cart.description')}</p>
        </div>
      </div>
      {!cart.length ? (
        <div className="empty-state cart-empty">
          <span className="empty-state__icon">
            <ShoppingBagOutlinedIcon />
          </span>
          <h2>{t('cart.empty')}</h2>
          <p>{t('cart.emptyHint')}</p>
          <Button component={Link} to="/products" variant="contained">
            {t('cart.continue')}
          </Button>
        </div>
      ) : (
        <div className="cart-layout">
          <div className="cart-items">
            {cart.map((item) => (
              <article className="cart-item" key={item.variantId}>
                <Link to={`/products/${item.productSlug}`} className="cart-item__image">
                  {item.imageUrl ? (
                    <img src={item.imageUrl} alt="" loading="lazy" />
                  ) : (
                    <ImageNotSupportedRoundedIcon />
                  )}
                </Link>
                <div className="cart-item__copy">
                  <Link to={`/products/${item.productSlug}`}>
                    {language === 'en' ? item.productNameEn : item.productNameAr}
                  </Link>
                  <span>{language === 'en' ? item.variantNameEn : item.variantNameAr}</span>
                  <strong>
                    {item.priceSyp
                      ? formatPrice(item.priceSyp, 'SYP', language)
                      : formatPrice(item.originalPrice, item.originalCurrency, language)}
                  </strong>
                </div>
                <div className="cart-item__actions">
                  <div className="quantity-control">
                    <button type="button" onClick={() => decrementItem(item.variantId)}>
                      <RemoveRoundedIcon fontSize="small" />
                    </button>
                    <strong>{item.quantity}</strong>
                    <button type="button" onClick={() => incrementItem(item.variantId)}>
                      <AddRoundedIcon fontSize="small" />
                    </button>
                  </div>
                  <IconButton
                    color="error"
                    aria-label={t('cart.remove')}
                    onClick={() => removeItem(item.variantId)}
                  >
                    <DeleteOutlineRoundedIcon />
                  </IconButton>
                </div>
              </article>
            ))}
          </div>
          <aside className="cart-summary">
            <h2>{t('cart.summary')}</h2>
            <div>
              <span>{t('cart.subtotal')}</span>
              <strong>{formatPrice(String(subtotal), 'SYP', language)}</strong>
            </div>
            <Button component={Link} to="/checkout" variant="contained" size="large" fullWidth>
              {t('cart.checkout')}
            </Button>
            <Alert severity="info">{t('cart.checkoutNext')}</Alert>
          </aside>
        </div>
      )}
    </div>
  );
}
