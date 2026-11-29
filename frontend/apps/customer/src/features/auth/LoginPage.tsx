import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import VisibilityOffRoundedIcon from '@mui/icons-material/VisibilityOffRounded';
import VisibilityRoundedIcon from '@mui/icons-material/VisibilityRounded';
import {
  Alert,
  Button,
  CircularProgress,
  IconButton,
  InputAdornment,
  TextField,
} from '@mui/material';
import { normalizeApiError } from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';

import { AuthShell } from '@/features/auth/AuthShell';
import {
  createCustomerSession,
  customerSessionQueryKey,
  type CustomerSession,
} from '@/features/auth/useCustomerAuth';

const phonePattern = /^\+[1-9]\d{7,14}$/;

export function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const [phoneNumber, setPhoneNumber] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [validationError, setValidationError] = useState('');

  const loginMutation = useMutation({
    mutationFn: (): Promise<CustomerSession> => createCustomerSession(phoneNumber, password),
    onSuccess: (session) => {
      queryClient.setQueryData(customerSessionQueryKey, session);
      const returnTo = searchParams.get('returnTo');
      const destination =
        returnTo?.startsWith('/') && !returnTo.startsWith('//') ? returnTo : '/account';
      void navigate(destination, { replace: true });
    },
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    loginMutation.reset();
    if (!phonePattern.test(phoneNumber.trim())) {
      setValidationError(t('auth.invalidPhone'));
      return;
    }
    if (!password) {
      setValidationError(t('auth.passwordRequired'));
      return;
    }
    setValidationError('');
    loginMutation.mutate();
  };

  const apiError = loginMutation.error ? normalizeApiError(loginMutation.error) : null;
  const errorMessage = apiError
    ? t(
        apiError.code === 'invalid_credentials'
          ? 'auth.invalidCredentials'
          : apiError.code === 'phone_not_verified'
            ? 'auth.phoneNotVerified'
            : apiError.code === 'login_rate_limited'
              ? 'auth.rateLimited'
              : apiError.code === 'customer_account_inactive'
                ? 'auth.accountInactive'
                : 'auth.genericError',
      )
    : validationError;

  return (
    <AuthShell
      title={t('auth.loginTitle')}
      subtitle={t('auth.loginSubtitle')}
      footer={
        <p className="auth-footer-text">
          {t('auth.noAccount')} <Link to="/activate">{t('auth.createAccount')}</Link>
        </p>
      }
    >
      {errorMessage && <Alert severity="error">{errorMessage}</Alert>}
      <form className="auth-form" onSubmit={submit} noValidate>
        <TextField
          autoFocus
          fullWidth
          dir="ltr"
          label={t('auth.phoneLabel')}
          placeholder="+963 9xx xxx xxx"
          value={phoneNumber}
          onChange={(event) => setPhoneNumber(event.target.value.replace(/\s/g, ''))}
          autoComplete="tel"
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <PhoneIphoneRoundedIcon />
                </InputAdornment>
              ),
            },
          }}
        />
        <TextField
          fullWidth
          label={t('auth.passwordLabel')}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          type={showPassword ? 'text' : 'password'}
          autoComplete="current-password"
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <LockOutlinedIcon />
                </InputAdornment>
              ),
              endAdornment: (
                <InputAdornment position="end">
                  <IconButton
                    onClick={() => setShowPassword((current) => !current)}
                    aria-label={t('auth.togglePassword')}
                    edge="end"
                  >
                    {showPassword ? <VisibilityOffRoundedIcon /> : <VisibilityRoundedIcon />}
                  </IconButton>
                </InputAdornment>
              ),
            },
          }}
        />
        <Link className="auth-forgot-link" to="/forgot-password">
          {t('auth.forgotPassword')}
        </Link>
        <Button
          type="submit"
          variant="contained"
          size="large"
          fullWidth
          disabled={loginMutation.isPending}
        >
          {loginMutation.isPending ? (
            <CircularProgress size={23} color="inherit" />
          ) : (
            t('auth.login')
          )}
        </Button>
      </form>
    </AuthShell>
  );
}
