import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

export function BrandLogo() {
  const { t } = useTranslation();
  return (
    <Link to="/" className="brand-logo" aria-label={t('brand.name')}>
      <span className="brand-logo__wordmark">
        <strong>Royal</strong>
        <b>Market</b>
      </span>
      <small>{t('brand.tagline')}</small>
    </Link>
  );
}
