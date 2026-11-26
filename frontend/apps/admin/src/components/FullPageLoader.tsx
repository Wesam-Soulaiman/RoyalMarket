import { Box, Stack } from '@mui/material';
import Skeleton from 'react-loading-skeleton';

import { RoyalSkeletonTheme } from '@/components/RoyalSkeletonTheme';
import { useUiStore } from '@/store/uiStore';

export function FullPageLoader() {
  const mode = useUiStore((state) => state.mode);
  const direction = document.documentElement.dir === 'ltr' ? 'ltr' : 'rtl';

  return (
    <Box
      aria-busy="true"
      aria-label="Loading"
      aria-live="polite"
      role="status"
      sx={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        bgcolor: mode === 'dark' ? '#0F1216' : '#F5F7FB',
      }}
    >
      <RoyalSkeletonTheme direction={direction} mode={mode}>
        <Stack spacing={2} sx={{ width: 'min(560px, calc(100vw - 40px))' }}>
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
            <Skeleton circle width={48} height={48} />
            <Box sx={{ flex: 1 }}>
              <Skeleton height={20} width="52%" />
              <Skeleton height={14} width="34%" />
            </Box>
          </Stack>

          <Skeleton height={150} borderRadius={18} />

          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' },
              gap: 1.5,
            }}
          >
            {Array.from({ length: 3 }, (_, index) => (
              <Box key={index}>
                <Skeleton height={72} borderRadius={16} />
              </Box>
            ))}
          </Box>
        </Stack>
      </RoyalSkeletonTheme>
    </Box>
  );
}
