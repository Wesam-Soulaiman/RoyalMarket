import { Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

export default function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <Card sx={{ borderRadius: 4 }}>
      <CardContent sx={{ py: 9 }}>
        <Stack spacing={2} sx={{ alignItems: 'center', textAlign: 'center' }}>
          <Typography variant="h1" color="primary.main">
            404
          </Typography>
          <Typography variant="h2">{t('notFoundTitle')}</Typography>
          <Button component={Link} to="/" variant="contained">
            {t('backToDashboard')}
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
