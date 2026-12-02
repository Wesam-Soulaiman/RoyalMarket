import ChevronLeftRoundedIcon from '@mui/icons-material/ChevronLeftRounded';
import ChevronRightRoundedIcon from '@mui/icons-material/ChevronRightRounded';
import { Button, IconButton } from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import Skeleton from 'react-loading-skeleton';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { CategoryCard } from '@/components/CategoryCard';
import { ErrorState } from '@/components/ErrorState';
import { ProductCard } from '@/components/ProductCard';
import { ProductGridSkeleton } from '@/components/ProductGridSkeleton';
import { storefrontApi, type StorefrontMarketingBanner } from '@royalmarket/api-client';

export function HomePage() {
  const { t } = useTranslation();
  const categoriesQuery = useQuery({
    queryKey: storefrontQueryKeys.categories,
    queryFn: () => storefrontApi.getCategories(storefrontSlug),
  });
  const bannersQuery = useQuery({
    queryKey: storefrontQueryKeys.banners,
    queryFn: () => storefrontApi.getBanners(storefrontSlug),
    staleTime: 60_000,
  });
  const productsQuery = useQuery({
    queryKey: storefrontQueryKeys.products({ page: 1, page_size: 8 }),
    queryFn: () => storefrontApi.getProducts(storefrontSlug, { page: 1, page_size: 8 }),
  });

  return (
    <div className="site-container page-content home-page">
      {bannersQuery.isPending ? (
        <Skeleton height={310} borderRadius={28} />
      ) : bannersQuery.data?.length ? (
        <StorefrontBannerCarousel banners={bannersQuery.data} />
      ) : (
        <DefaultHero />
      )}

      <section className="store-section">
        <SectionHeader
          title={t('home.categoriesTitle')}
          description={t('home.categoriesDescription')}
        />
        {categoriesQuery.isError ? (
          <ErrorState onRetry={() => void categoriesQuery.refetch()} />
        ) : categoriesQuery.isPending ? (
          <div className="category-grid category-grid--loading">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton
                key={index}
                containerClassName="category-skeleton"
                height={158}
                borderRadius={20}
              />
            ))}
          </div>
        ) : (
          <div className="category-grid">
            {categoriesQuery.data
              .filter((category) => category.product_count > 0)
              .map((category) => (
                <CategoryCard category={category} key={category.id} />
              ))}
          </div>
        )}
      </section>

      <section className="store-section">
        <SectionHeader
          title={t('home.popularTitle')}
          description={t('home.popularDescription')}
          action
        />
        {productsQuery.isError ? (
          <ErrorState onRetry={() => void productsQuery.refetch()} />
        ) : productsQuery.isPending ? (
          <ProductGridSkeleton />
        ) : (
          <div className="product-grid">
            {productsQuery.data.results.map((product) => (
              <ProductCard product={product} key={product.id} />
            ))}
          </div>
        )}
      </section>

      <section className="home-promo">
        <div>
          <span>{t('home.promoEyebrow')}</span>
          <h2>{t('home.promoTitle')}</h2>
          <p>{t('home.promoDescription')}</p>
        </div>
        <Button component={Link} to="/products" variant="contained" color="secondary">
          {t('home.promoAction')}
        </Button>
      </section>
    </div>
  );
}

function DefaultHero() {
  const { t } = useTranslation();
  return (
    <section className="hero-section">
      <div className="hero-section__copy">
        <span className="hero-eyebrow">{t('hero.eyebrow')}</span>
        <h1>{t('hero.title')}</h1>
        <p>{t('hero.description')}</p>
        <div className="hero-actions">
          <Button
            component={Link}
            to="/products"
            variant="contained"
            color="secondary"
            size="large"
          >
            {t('hero.shopNow')}
          </Button>
        </div>
      </div>
      <div className="hero-section__art" aria-hidden="true">
        <span className="hero-section__bubble hero-section__bubble--one" />
        <span className="hero-section__bubble hero-section__bubble--two" />
        <img src="/grocery-bag-hero.webp" alt="" />
      </div>
    </section>
  );
}

function StorefrontBannerCarousel({ banners }: { banners: StorefrontMarketingBanner[] }) {
  const { t, i18n } = useTranslation();
  const [activeIndex, setActiveIndex] = useState(0);
  const isArabic = i18n.resolvedLanguage !== 'en';
  useEffect(() => {
    if (banners.length < 2) return undefined;
    const timer = window.setInterval(
      () => setActiveIndex((current) => (current + 1) % banners.length),
      6500,
    );
    return () => window.clearInterval(timer);
  }, [banners.length]);
  const visibleIndex = activeIndex % banners.length;

  const move = (direction: number) => {
    setActiveIndex((current) => (current + direction + banners.length) % banners.length);
  };

  return (
    <section className="banner-carousel" aria-roledescription="carousel">
      {banners.map((banner, index) => {
        const title = isArabic ? banner.title_ar : banner.title_en;
        const description = isArabic ? banner.description_ar : banner.description_en;
        const button = isArabic ? banner.button_label_ar : banner.button_label_en;
        const alt = (isArabic ? banner.alt_text_ar : banner.alt_text_en) || title;
        const active = index === visibleIndex;
        return (
          <article
            key={banner.id}
            className={`banner-slide${active ? ' banner-slide--active' : ''}`}
            aria-hidden={!active}
            style={{ backgroundColor: banner.background_color, color: banner.text_color }}
          >
            <picture className="banner-slide__media">
              {banner.desktop_url ? (
                <source media="(min-width: 720px)" srcSet={banner.desktop_url} />
              ) : null}
              <img
                src={banner.mobile_url ?? banner.desktop_url ?? ''}
                alt={alt}
                loading={index === 0 ? 'eager' : 'lazy'}
                fetchPriority={index === 0 ? 'high' : 'auto'}
                width={banner.desktop_width || banner.mobile_width}
                height={banner.desktop_height || banner.mobile_height}
              />
            </picture>
            <span
              className="banner-slide__overlay"
              style={{
                background: `linear-gradient(${isArabic ? '270deg' : '90deg'}, ${banner.background_color} 0%, ${banner.background_color}EE 42%, transparent 78%)`,
              }}
            />
            <div className="banner-slide__copy">
              <span className="hero-eyebrow" style={{ color: banner.text_color }}>
                {t('hero.offers')}
              </span>
              <h1>{title}</h1>
              {description ? <p>{description}</p> : null}
              {banner.target_url && button ? (
                banner.is_external ? (
                  <Button
                    component="a"
                    href={banner.target_url}
                    target="_blank"
                    rel="noreferrer"
                    variant="contained"
                    color="secondary"
                    tabIndex={active ? 0 : -1}
                  >
                    {button}
                  </Button>
                ) : (
                  <Button
                    component={Link}
                    to={banner.target_url}
                    variant="contained"
                    color="secondary"
                    tabIndex={active ? 0 : -1}
                  >
                    {button}
                  </Button>
                )
              ) : null}
            </div>
          </article>
        );
      })}
      {banners.length > 1 ? (
        <>
          <IconButton
            className="banner-carousel__arrow banner-carousel__arrow--previous"
            aria-label={t('home.bannerPrevious')}
            onClick={() => move(-1)}
          >
            {isArabic ? <ChevronRightRoundedIcon /> : <ChevronLeftRoundedIcon />}
          </IconButton>
          <IconButton
            className="banner-carousel__arrow banner-carousel__arrow--next"
            aria-label={t('home.bannerNext')}
            onClick={() => move(1)}
          >
            {isArabic ? <ChevronLeftRoundedIcon /> : <ChevronRightRoundedIcon />}
          </IconButton>
          <div className="banner-carousel__dots">
            {banners.map((banner, index) => (
              <button
                key={banner.id}
                type="button"
                className={index === visibleIndex ? 'is-active' : ''}
                aria-label={t('home.bannerGoTo', { index: index + 1 })}
                aria-current={index === visibleIndex}
                onClick={() => setActiveIndex(index)}
              />
            ))}
          </div>
        </>
      ) : null}
    </section>
  );
}

function SectionHeader({
  title,
  description,
  action = false,
}: {
  title: string;
  description: string;
  action?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div className="section-header">
      <div>
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {action ? (
        <Link to="/products" className="section-link">
          {t('home.viewAll')}
        </Link>
      ) : null}
    </div>
  );
}
