import { Box, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

export function BrandMark({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();

  return (
    <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
      <Box
        aria-hidden="true"
        sx={{
          width: 38,
          height: 38,
          borderRadius: '12px 12px 12px 4px',
          bgcolor: 'primary.main',
          color: 'common.white',
          display: 'grid',
          placeItems: 'center',
          fontSize: 20,
          fontWeight: 800,
          boxShadow: '0 8px 22px rgba(34,179,164,.24)',
        }}
      >
        R
      </Box>
      {!compact && (
        <Box>
          <Typography sx={{ fontWeight: 800, lineHeight: 1.1, letterSpacing: '-.02em' }}>
            {t('brand')}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {t('adminPanel')}
          </Typography>
        </Box>
      )}
    </Stack>
  );
}
