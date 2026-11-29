import AddRoundedIcon from '@mui/icons-material/AddRounded';
import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import ImageNotSupportedRoundedIcon from '@mui/icons-material/ImageNotSupportedRounded';
import RemoveRoundedIcon from '@mui/icons-material/RemoveRounded';
import ScaleRoundedIcon from '@mui/icons-material/ScaleRounded';
import { Button } from '@mui/material';
import type { StorefrontProduct, StorefrontProductImage } from '@royalmarket/api-client';
import { storefrontApi } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import Skeleton from 'react-loading-skeleton';
import { useTranslation } from 'react-i18next';
import { Link, useParams } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { ErrorState } from '@/components/ErrorState';
import { useShopStore } from '@/store/shopStore';
import {
  defaultVariant,
  effectivePrice,
  formatPrice,
  localized,
  localizedDescription,
} from '@/utils/catalog';

export function ProductDetailPage() {
  const { productSlug = '' } = useParams();
  const productQuery = useQuery({
    queryKey: storefrontQueryKeys.product(productSlug),
    queryFn: () => storefrontApi.getProduct(storefrontSlug, productSlug),
    enabled: Boolean(productSlug),
  });

  if (productQuery.isError) return <ErrorState onRetry={() => void productQuery.refetch()} />;
  if (productQuery.isPending) return <ProductDetailSkeleton />;
  return <ProductDetailContent product={productQuery.data} key={productQuery.data.id} />;
}

function ProductDetailContent({ product }: { product: StorefrontProduct }) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? 'ar';
  const initialVariant = defaultVariant(product);
  const [variantId, setVariantId] = useState(initialVariant?.id ?? '');
  const [imageId, setImageId] = useState(
    (product.images.find((image) => image.is_primary) ?? product.images[0])?.id ?? '',
  );
  const variant = product.variants.find((item) => item.id === variantId) ?? initialVariant;
  const image = product.images.find((item) => item.id === imageId) ?? product.images[0];
  const cartItem = useShopStore((state) =>
    variant ? state.cart.find((item) => item.variantId === variant.id) : undefined,
  );
  const addItem = useShopStore((state) => state.addItem);
  const incrementItem = useShopStore((state) => state.incrementItem);
  const decrementItem = useShopStore((state) => state.decrementItem);

  if (!variant) return null;
  const price = effectivePrice(variant);

  return (
    <div className="site-container page-content product-detail-page">
      <Link to="/products" className="back-link">
        {t('nav.products')}
      </Link>
      <div className="product-detail">
        <ProductGallery
          images={product.images}
          activeImage={image}
          language={language}
          onSelect={setImageId}
        />
        <div className="product-detail__content">
          <div className="product-detail__meta">
            <span>{localized(product.category, language)}</span>
            {product.brand ? <span>{localized(product.brand, language)}</span> : null}
          </div>
          <h1>{localized(product, language)}</h1>
          <div className="product-detail__availability">
            <CheckCircleRoundedIcon fontSize="small" />
            {t('product.available')}
          </div>
          <p className="product-detail__description">{localizedDescription(product, language)}</p>
          <div className="detail-divider" />
          <div className="variant-selector">
            <h2>{t('product.chooseVariant')}</h2>
            <div>
              {product.variants.map((item) => (
                <button
                  type="button"
                  className={variant.id === item.id ? 'active' : ''}
                  key={item.id}
                  onClick={() => setVariantId(item.id)}
                >
                  {localized(item, language)}
                </button>
              ))}
            </div>
          </div>
          {variant.option_selections.length ? (
            <div className="selected-options">
              {variant.option_selections.map((selection) => (
                <span key={selection.option_code}>
                  {selection.color_hex ? (
                    <i style={{ backgroundColor: selection.color_hex }} />
                  ) : null}
                  {language === 'en' ? selection.value_name_en : selection.value_name_ar}
                </span>
              ))}
            </div>
          ) : null}
          {variant.sale_type === 'weight' ? (
            <div className="weight-notice">
              <ScaleRoundedIcon />
              <span>{t('product.weightNotice')}</span>
            </div>
          ) : null}
          <div className="product-detail__purchase">
            <div className="product-detail__price">
              <span>{t('product.quantity')}</span>
              <strong>{formatPrice(price.amount, price.currency, language)}</strong>
              {price.oldAmount ? (
                <del>{formatPrice(price.oldAmount, price.currency, language)}</del>
              ) : null}
            </div>
            {cartItem ? (
              <div className="detail-quantity-control">
                <button type="button" onClick={() => decrementItem(variant.id)}>
                  <RemoveRoundedIcon />
                </button>
                <strong>{cartItem.quantity}</strong>
                <button type="button" onClick={() => incrementItem(variant.id)}>
                  <AddRoundedIcon />
                </button>
              </div>
            ) : (
              <Button
                variant="contained"
                size="large"
                startIcon={<AddRoundedIcon />}
                onClick={() => addItem(product, variant)}
              >
                {t('product.add')}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ProductGallery({
  images,
  activeImage,
  language,
  onSelect,
}: {
  images: StorefrontProductImage[];
  activeImage: StorefrontProductImage | undefined;
  language: string;
  onSelect: (id: string) => void;
}) {
  return (
    <div className="product-gallery">
      <div className="product-gallery__main">
        {activeImage?.detail_url ? (
          <img
            src={activeImage.detail_url}
            alt={language === 'en' ? activeImage.alt_text_en : activeImage.alt_text_ar}
            width={activeImage.detail_width || 1200}
            height={activeImage.detail_height || 1200}
          />
        ) : (
          <ImageNotSupportedRoundedIcon />
        )}
      </div>
      {images.length > 1 ? (
        <div className="product-gallery__thumbs">
          {images.map((item) => (
            <button
              type="button"
              className={item.id === activeImage?.id ? 'active' : ''}
              key={item.id}
              onClick={() => onSelect(item.id)}
            >
              {item.thumbnail_url ? (
                <img
                  src={item.thumbnail_url}
                  alt={language === 'en' ? item.alt_text_en : item.alt_text_ar}
                  loading="lazy"
                />
              ) : (
                <ImageNotSupportedRoundedIcon />
              )}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function ProductDetailSkeleton() {
  return (
    <div className="site-container page-content product-detail-skeleton" aria-hidden="true">
      <Skeleton height={520} borderRadius={24} />
      <div className="product-detail-skeleton__content">
        <Skeleton width="24%" />
        <Skeleton height={44} width="82%" />
        <Skeleton count={3} />
        <Skeleton height={52} borderRadius={14} />
        <Skeleton height={52} borderRadius={14} />
      </div>
    </div>
  );
}
