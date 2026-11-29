import BakeryDiningRoundedIcon from '@mui/icons-material/BakeryDiningRounded';
import CheckroomRoundedIcon from '@mui/icons-material/CheckroomRounded';
import CleaningServicesRoundedIcon from '@mui/icons-material/CleaningServicesRounded';
import LocalGroceryStoreRoundedIcon from '@mui/icons-material/LocalGroceryStoreRounded';
import LocalDrinkRoundedIcon from '@mui/icons-material/LocalDrinkRounded';
import SpaRoundedIcon from '@mui/icons-material/SpaRounded';
import type { StorefrontCategoryNode } from '@royalmarket/api-client';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { localized } from '@/utils/catalog';

const categoryStyle: Record<string, { icon: ReactNode; className: string }> = {
  groceries: { icon: <LocalGroceryStoreRoundedIcon />, className: 'category-card--violet' },
  'fresh-produce': { icon: <SpaRoundedIcon />, className: 'category-card--green' },
  beverages: { icon: <LocalDrinkRoundedIcon />, className: 'category-card--orange' },
  'household-cleaning': {
    icon: <CleaningServicesRoundedIcon />,
    className: 'category-card--blue',
  },
  'personal-care': { icon: <CheckroomRoundedIcon />, className: 'category-card--pink' },
  bakery: { icon: <BakeryDiningRoundedIcon />, className: 'category-card--orange' },
};

export function CategoryCard({ category }: { category: StorefrontCategoryNode }) {
  const { i18n } = useTranslation();
  const style = categoryStyle[category.slug] ?? {
    icon: <LocalGroceryStoreRoundedIcon />,
    className: 'category-card--green',
  };

  return (
    <Link to={`/products?category=${category.slug}`} className={`category-card ${style.className}`}>
      <span className="category-card__icon">{style.icon}</span>
      <span className="category-card__name">
        {localized(category, i18n.resolvedLanguage ?? 'ar')}
      </span>
      <span className="category-card__count">{category.product_count}</span>
    </Link>
  );
}
