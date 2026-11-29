import { Button } from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import Skeleton from 'react-loading-skeleton';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { CategoryCard } from '@/components/CategoryCard';
import { ErrorState } from '@/components/ErrorState';
import { ProductCard } from '@/components/ProductCard';
import { ProductGridSkeleton } from '@/components/ProductGridSkeleton';
import { storefrontApi } from '@royalmarket/api-client';

export function HomePage() {
  const { t } = useTranslation();
  const categoriesQuery = useQuery({
    queryKey: storefrontQueryKeys.categories,
    queryFn: () => storefrontApi.getCategories(storefrontSlug),
  });
  const productsQuery = useQuery({
    queryKey: storefrontQueryKeys.products({ page: 1, page_size: 8 }),
    queryFn: () => storefrontApi.getProducts(storefrontSlug, { page: 1, page_size: 8 }),
  });

  return (
    <div className="site-container page-content home-page">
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
