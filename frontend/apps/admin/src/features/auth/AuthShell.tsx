import TranslateRoundedIcon from '@mui/icons-material/TranslateRounded';
import {
  Box,
  Card,
  CardContent,
  Container,
  IconButton,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { BrandMark } from '@/components/BrandMark';

interface AuthShellProps {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function AuthShell({ title, subtitle, children, footer }: AuthShellProps) {
  const { t, i18n } = useTranslation(['auth', 'common']);
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';

  return (
    <Box
      component="main"
      sx={{
        minHeight: '100vh',
        position: 'relative',
        overflow: 'hidden',
        display: 'grid',
        placeItems: 'center',
        py: { xs: 3, md: 6 },
        bgcolor: 'background.default',
        backgroundImage: (theme) =>
          `radial-gradient(circle at 10% 10%, ${alpha(theme.palette.primary.main, 0.14)}, transparent 34%), radial-gradient(circle at 90% 86%, ${alpha(theme.palette.warning.main, 0.09)}, transparent 26%)`,
      }}
    >
      <Box
        aria-hidden="true"
        sx={{
          position: 'absolute',
          insetInlineEnd: '-130px',
          top: '-110px',
          width: 340,
          height: 340,
          borderRadius: '50%',
          border: '58px solid',
          borderColor: (theme) => alpha(theme.palette.primary.main, 0.07),
        }}
      />
      <Container maxWidth="sm" sx={{ position: 'relative' }}>
        <Stack spacing={3} sx={{ alignItems: 'center' }}>
          <Stack
            direction="row"
            sx={{ justifyContent: 'space-between', width: '100%', alignItems: 'center' }}
          >
            <BrandMark />
            <Tooltip title={t('common:switchLanguage')}>
              <IconButton
                onClick={() => void i18n.changeLanguage(language === 'ar' ? 'en' : 'ar')}
                aria-label={t('common:switchLanguage')}
                sx={{ border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}
              >
                <TranslateRoundedIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Stack>

          <Card sx={{ width: '100%', overflow: 'visible' }}>
            <CardContent sx={{ p: { xs: 3, sm: 4.5 }, '&:last-child': { pb: { xs: 3, sm: 4.5 } } }}>
              <Stack spacing={3}>
                <Box>
                  <Typography variant="h3" component="h1">
                    {title}
                  </Typography>
                  <Typography color="text.secondary" sx={{ mt: 1 }}>
                    {subtitle}
                  </Typography>
                </Box>
                {children}
                {footer}
              </Stack>
            </CardContent>
          </Card>
        </Stack>
      </Container>
    </Box>
  );
}
