import ConstructionRoundedIcon from '@mui/icons-material/ConstructionRounded';
import { Box, Card, CardContent, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

export default function PlaceholderPage({ titleKey }: { titleKey: string }) {
  const { t } = useTranslation();

  return (
    <Card sx={{ borderRadius: 4 }}>
      <CardContent sx={{ py: { xs: 6, md: 9 }, textAlign: 'center' }}>
        <Stack spacing={1.5} sx={{ alignItems: 'center' }}>
          <Box
            sx={{
              width: 64,
              height: 64,
              borderRadius: 4,
              bgcolor: 'primary.light',
              color: 'primary.dark',
              display: 'grid',
              placeItems: 'center',
            }}
          >
            <ConstructionRoundedIcon fontSize="large" />
          </Box>
          <Typography variant="h2">{t(titleKey)}</Typography>
          <Typography color="text.secondary">{t('comingSoon')}</Typography>
        </Stack>
      </CardContent>
    </Card>
  );
}
