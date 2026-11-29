import Skeleton from 'react-loading-skeleton';

export function ProductGridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <div className="product-grid" aria-hidden="true">
      {Array.from({ length: count }, (_, index) => (
        <article className="product-card product-card--skeleton" key={index}>
          <Skeleton height="100%" borderRadius={18} />
          <div className="product-card__body">
            <Skeleton width="45%" />
            <Skeleton height={23} />
            <Skeleton width="65%" />
          </div>
        </article>
      ))}
    </div>
  );
}
