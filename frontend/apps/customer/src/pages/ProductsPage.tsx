import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import { Button, IconButton } from '@mui/material';
import { storefrontApi } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { ErrorState } from '@/components/ErrorState';
import { ProductCard } from '@/components/ProductCard';
import { ProductGridSkeleton } from '@/components/ProductGridSkeleton';
import { flattenCategories, localized } from '@/utils/catalog';

const PAGE_SIZE = 12;

export function ProductsPage() {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? 'ar';
  const [params, setParams] = useSearchParams();
  const page = Math.max(1, Number(params.get('page')) || 1);
  const search = params.get('search') ?? '';
  const category = params.get('category') ?? '';
  const offers = params.get('offers') === 'true';
  const [draftSearch, setDraftSearch] = useState<string | null>(null);
  const searchValue = draftSearch ?? search;

  const filters = { page, page_size: PAGE_SIZE, search, category, offers };
  const categoriesQuery = useQuery({
    queryKey: storefrontQueryKeys.categories,
    queryFn: () => storefrontApi.getCategories(storefrontSlug),
  });
  const productsQuery = useQuery({
    queryKey: storefrontQueryKeys.products(filters),
    queryFn: () => storefrontApi.getProducts(storefrontSlug, filters),
  });

  const updateParams = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next);
  };
  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    updateParams({ search: searchValue.trim() || null, page: null });
    setDraftSearch(null);
  };
  const categories = categoriesQuery.data
    ? flattenCategories(categoriesQuery.data).filter((item) => item.product_count > 0)
    : [];
  const totalPages = productsQuery.data
    ? Math.max(1, Math.ceil(productsQuery.data.count / PAGE_SIZE))
    : 1;

  return (
    <div className="site-container page-content catalog-page">
      <div className="page-heading">
        <div>
          <span className="page-kicker">Royal Market</span>
          <h1>{offers ? t('nav.offers') : t('catalog.title')}</h1>
          <p>{t('catalog.description')}</p>
        </div>
        <form className="catalog-search" onSubmit={submitSearch}>
          <SearchRoundedIcon />
          <input
            value={searchValue}
            onChange={(event) => setDraftSearch(event.target.value)}
            placeholder={t('header.search')}
            aria-label={t('header.search')}
          />
          {searchValue ? (
            <IconButton
              size="small"
              onClick={() => setDraftSearch('')}
              aria-label={t('catalog.clear')}
            >
              <CloseRoundedIcon fontSize="small" />
            </IconButton>
          ) : null}
          <Button type="submit" variant="contained">
            {t('catalog.searchAction')}
          </Button>
        </form>
      </div>

      <div className="category-filter" aria-label={t('home.categoriesTitle')}>
        <button
          type="button"
          className={!category ? 'active' : ''}
          onClick={() => updateParams({ category: null, page: null })}
        >
          {t('catalog.all')}
        </button>
        {categories.map((item) => (
          <button
            type="button"
            className={category === item.slug ? 'active' : ''}
            key={item.id}
            onClick={() => updateParams({ category: item.slug, page: null })}
          >
            {localized(item, language)}
            <span>{item.product_count}</span>
          </button>
        ))}
      </div>

      {productsQuery.data ? (
        <div className="catalog-result-count">
          {t('catalog.results', { count: productsQuery.data.count })}
        </div>
      ) : null}

      {productsQuery.isError ? (
        <ErrorState onRetry={() => void productsQuery.refetch()} />
      ) : productsQuery.isPending ? (
        <ProductGridSkeleton count={PAGE_SIZE} />
      ) : productsQuery.data.results.length ? (
        <>
          <div className="product-grid">
            {productsQuery.data.results.map((product) => (
              <ProductCard product={product} key={product.id} />
            ))}
          </div>
          <div className="pagination-bar">
            <Button
              variant="outlined"
              disabled={page <= 1}
              onClick={() => updateParams({ page: String(page - 1) })}
            >
              {t('catalog.previous')}
            </Button>
            <span>{t('catalog.page', { page })}</span>
            <Button
              variant="outlined"
              disabled={page >= totalPages}
              onClick={() => updateParams({ page: String(page + 1) })}
            >
              {t('catalog.next')}
            </Button>
          </div>
        </>
      ) : (
        <div className="empty-state">
          <SearchRoundedIcon className="empty-state__large-icon" />
          <h2>{t('catalog.noResults')}</h2>
          <p>{t('catalog.noResultsHint')}</p>
          <Button variant="contained" onClick={() => setParams({})}>
            {t('catalog.clear')}
          </Button>
        </div>
      )}
    </div>
  );
}
