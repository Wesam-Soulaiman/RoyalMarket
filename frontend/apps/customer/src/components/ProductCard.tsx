import AddRoundedIcon from '@mui/icons-material/AddRounded';
import FavoriteBorderRoundedIcon from '@mui/icons-material/FavoriteBorderRounded';
import FavoriteRoundedIcon from '@mui/icons-material/FavoriteRounded';
import ImageNotSupportedRoundedIcon from '@mui/icons-material/ImageNotSupportedRounded';
import RemoveRoundedIcon from '@mui/icons-material/RemoveRounded';
import { IconButton, Tooltip } from '@mui/material';
import type { StorefrontProduct } from '@royalmarket/api-client';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useShopStore } from '@/store/shopStore';
import {
  defaultVariant,
  discountPercent,
  effectivePrice,
  formatPrice,
  localized,
} from '@/utils/catalog';

export function ProductCard({ product }: { product: StorefrontProduct }) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? 'ar';
  const variant = defaultVariant(product);
  const cartItem = useShopStore((state) =>
    variant ? state.cart.find((item) => item.variantId === variant.id) : undefined,
  );
  const isFavorite = useShopStore((state) => state.favoriteProductIds.includes(product.id));
  const addItem = useShopStore((state) => state.addItem);
  const incrementItem = useShopStore((state) => state.incrementItem);
  const decrementItem = useShopStore((state) => state.decrementItem);
  const toggleFavorite = useShopStore((state) => state.toggleFavorite);
  const image = product.images.find((item) => item.is_primary) ?? product.images[0];

  if (!variant) return null;
  const price = effectivePrice(variant);
  const discount = discountPercent(variant);

  return (
    <article className="product-card" data-testid="product-card" data-product-slug={product.slug}>
      <div className="product-card__visual">
        {variant.promotion ? (
          <span className="product-card__offer">
            {variant.promotion.discount_type === 'percentage'
              ? `-${Number(variant.promotion.value)}%`
              : t('product.buyGetOffer', {
                  buy: variant.promotion.buy_quantity,
                  get: variant.promotion.get_quantity,
                })}
          </span>
        ) : discount ? (
          <span className="product-card__offer">-{discount}%</span>
        ) : null}
        <Tooltip title={isFavorite ? t('product.favoriteRemove') : t('product.favoriteAdd')}>
          <IconButton
            className="product-card__favorite"
            aria-label={isFavorite ? t('product.favoriteRemove') : t('product.favoriteAdd')}
            onClick={() => toggleFavorite(product.id)}
          >
            {isFavorite ? <FavoriteRoundedIcon color="error" /> : <FavoriteBorderRoundedIcon />}
          </IconButton>
        </Tooltip>
        <Link to={`/products/${product.slug}`} aria-label={localized(product, language)}>
          {image?.card_url ? (
            <img
              src={image.card_url}
              alt={language === 'en' ? image.alt_text_en : image.alt_text_ar}
              width={image.card_width || 720}
              height={image.card_height || 720}
              loading="lazy"
            />
          ) : (
            <span className="product-card__fallback">
              <ImageNotSupportedRoundedIcon />
            </span>
          )}
        </Link>
      </div>
      <div className="product-card__body">
        <div className="product-card__meta">
          <span>
            {product.brand
              ? localized(product.brand, language)
              : localized(product.category, language)}
          </span>
          <span>{localized(variant, language)}</span>
        </div>
        <Link to={`/products/${product.slug}`} className="product-card__title">
          {localized(product, language)}
        </Link>
        <div className="product-card__footer">
          <div className="product-card__price">
            <strong>{formatPrice(price.amount, price.currency, language)}</strong>
            {price.oldAmount ? (
              <del>{formatPrice(price.oldAmount, price.currency, language)}</del>
            ) : null}
          </div>
          {cartItem ? (
            <div className="quantity-control" aria-label={t('product.quantity')}>
              <button type="button" onClick={() => decrementItem(variant.id)}>
                <RemoveRoundedIcon fontSize="small" />
              </button>
              <strong>{cartItem.quantity}</strong>
              <button type="button" onClick={() => incrementItem(variant.id)}>
                <AddRoundedIcon fontSize="small" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="product-card__add"
              aria-label={t('product.add')}
              onClick={() => addItem(product, variant)}
            >
              <AddRoundedIcon />
              <span>{t('product.add')}</span>
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
