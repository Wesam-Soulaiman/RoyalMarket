import { Button } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <div className="site-container page-content">
      <div className="empty-state">
        <strong className="not-found-code">404</strong>
        <h1>{t('common.notFound')}</h1>
        <Button component={Link} to="/" variant="contained">
          {t('common.backHome')}
        </Button>
      </div>
    </div>
  );
}
