import LanguageRoundedIcon from '@mui/icons-material/LanguageRounded';
import PointOfSaleRoundedIcon from '@mui/icons-material/PointOfSaleRounded';
import { Alert, Box, Button, CircularProgress, IconButton, Paper, Typography } from '@mui/material';
import { authApi, isUnauthorized, type EmployeeMembership } from '@royalmarket/api-client';
import { useQuery } from '@tanstack/react-query';

import { LoginScreen } from '@/LoginScreen';
import { POSScreen } from '@/POSScreen';
import { tr, type POSLanguage } from '@/language';

interface AppProps {
  language: POSLanguage;
  onLanguageChange: (language: POSLanguage) => void;
}

export default function App({ language, onLanguageChange }: AppProps) {
  const sessionQuery = useQuery({
    queryKey: ['pos', 'session'],
    queryFn: authApi.me,
    retry: false,
  });

  if (sessionQuery.isPending) {
    return (
      <Box className="centered-screen">
        <CircularProgress />
      </Box>
    );
  }
  if (sessionQuery.error && isUnauthorized(sessionQuery.error)) {
    return (
      <LoginScreen
        language={language}
        onLanguageChange={onLanguageChange}
        onSignedIn={() => void sessionQuery.refetch()}
      />
    );
  }
  if (sessionQuery.error || !sessionQuery.data) {
    return (
      <Box className="centered-screen">
        <Alert
          severity="error"
          action={
            <Button color="inherit" onClick={() => void sessionQuery.refetch()}>
              {tr(language, 'إعادة المحاولة', 'Retry')}
            </Button>
          }
        >
          {tr(language, 'تعذر الاتصال بنظام الكاشير.', 'Could not connect to the POS system.')}
        </Alert>
      </Box>
    );
  }

  const membership = resolvePOSMembership(sessionQuery.data.employee_memberships);
  if (!membership) {
    return (
      <Box className="centered-screen">
        <Paper className="access-card">
          <PointOfSaleRoundedIcon color="primary" sx={{ fontSize: 64 }} />
          <Typography variant="h5">
            {tr(language, 'لا تملك صلاحية الكاشير', 'POS access is not assigned')}
          </Typography>
          <Typography color="text.secondary">
            {tr(
              language,
              'أضف صلاحيات POS للموظف من لوحة الأدوار والصلاحيات.',
              'Assign POS permissions to this employee from roles and permissions.',
            )}
          </Typography>
          <Box sx={{ display: 'flex', justifyContent: 'center', gap: 1 }}>
            <IconButton
              aria-label={tr(language, 'تغيير اللغة', 'Change language')}
              onClick={() => onLanguageChange(language === 'ar' ? 'en' : 'ar')}
            >
              <LanguageRoundedIcon />
            </IconButton>
            <Button
              variant="outlined"
              onClick={() => {
                void authApi.logout().then(() => sessionQuery.refetch());
              }}
            >
              {tr(language, 'تسجيل الخروج', 'Sign out')}
            </Button>
          </Box>
        </Paper>
      </Box>
    );
  }

  return (
    <POSScreen
      language={language}
      onLanguageChange={onLanguageChange}
      session={sessionQuery.data}
      membership={membership}
      onSignedOut={() => void sessionQuery.refetch()}
    />
  );
}

function resolvePOSMembership(memberships: EmployeeMembership[]): EmployeeMembership | null {
  return memberships.find((membership) => membership.permission_codes.includes('pos.sell')) ?? null;
}
