import RefreshRoundedIcon from '@mui/icons-material/RefreshRounded';
import WifiOffRoundedIcon from '@mui/icons-material/WifiOffRounded';
import { Button } from '@mui/material';
import { useTranslation } from 'react-i18next';

export function ErrorState({ onRetry }: { onRetry: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="empty-state" role="alert">
      <span className="empty-state__icon">
        <WifiOffRoundedIcon />
      </span>
      <h2>{t('common.error')}</h2>
      <Button variant="contained" startIcon={<RefreshRoundedIcon />} onClick={onRetry}>
        {t('common.retry')}
      </Button>
    </div>
  );
}
