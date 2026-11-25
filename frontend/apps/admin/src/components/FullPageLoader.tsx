import { Box, Skeleton, Stack } from '@mui/material';

export function FullPageLoader() {
  return (
    <Box
      aria-busy="true"
      aria-label="Loading"
      sx={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        bgcolor: 'background.default',
      }}
    >
      <Stack spacing={1.5} sx={{ width: 'min(360px, 80vw)' }}>
        <Skeleton variant="rounded" height={44} animation="wave" />
        <Skeleton variant="rounded" height={16} width="72%" animation="wave" />
        <Skeleton variant="rounded" height={16} width="48%" animation="wave" />
      </Stack>
    </Box>
  );
}
