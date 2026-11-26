import { zodResolver } from '@hookform/resolvers/zod';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import VisibilityOffRoundedIcon from '@mui/icons-material/VisibilityOffRounded';
import VisibilityRoundedIcon from '@mui/icons-material/VisibilityRounded';
import {
  Alert,
  Button,
  IconButton,
  InputAdornment,
  Link as MuiLink,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { authApi, normalizeApiError, type UserSession } from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router-dom';
import { z } from 'zod';

import { AuthShell } from '@/features/auth/AuthShell';
import { authQueryKey } from '@/features/auth/useAuth';

const loginSchema = z.object({
  phoneNumber: z.string().regex(/^\+[1-9]\d{7,14}$/),
  password: z.string().min(1),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { t } = useTranslation(['auth', 'common']);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showPassword, setShowPassword] = useState(false);
  const form = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { phoneNumber: '', password: '' },
  });

  const loginMutation = useMutation({
    mutationFn: ({ phoneNumber, password }: LoginValues): Promise<UserSession> =>
      authApi.login(phoneNumber, password),
    onSuccess: (user) => {
      queryClient.setQueryData(authQueryKey, user);
      void navigate('/', { replace: true });
    },
  });

  const normalizedError = useMemo(
    () => (loginMutation.error ? normalizeApiError(loginMutation.error) : null),
    [loginMutation.error],
  );
  const errorMessage = normalizedError
    ? t(
        normalizedError.code === 'phone_not_verified'
          ? 'auth:phoneNotVerified'
          : normalizedError.code === 'account_inactive'
            ? 'auth:accountInactive'
            : normalizedError.code === 'login_rate_limited'
              ? 'auth:loginRateLimited'
              : normalizedError.code === 'invalid_credentials'
                ? 'auth:invalidCredentials'
                : 'auth:genericError',
      )
    : null;

  return (
    <AuthShell title={t('auth:welcome')} subtitle={t('auth:subtitle')}>
      {errorMessage && <Alert severity="error">{errorMessage}</Alert>}

      <Stack
        component="form"
        noValidate
        spacing={2.25}
        onSubmit={(event) => {
          void form.handleSubmit((values) => loginMutation.mutate(values))(event);
        }}
      >
        <Controller
          name="phoneNumber"
          control={form.control}
          render={({ field, fieldState }) => (
            <TextField
              {...field}
              autoFocus
              dir="ltr"
              label={t('auth:phoneLabel')}
              placeholder={t('auth:phonePlaceholder')}
              autoComplete="tel"
              error={fieldState.invalid}
              helperText={fieldState.invalid ? t('auth:invalidPhone') : t('auth:phoneHint')}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <PhoneIphoneRoundedIcon fontSize="small" />
                    </InputAdornment>
                  ),
                },
              }}
            />
          )}
        />
        <Controller
          name="password"
          control={form.control}
          render={({ field, fieldState }) => (
            <TextField
              {...field}
              label={t('auth:passwordLabel')}
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              error={fieldState.invalid}
              helperText={fieldState.invalid ? t('auth:passwordRequired') : ' '}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <LockOutlinedIcon fontSize="small" />
                    </InputAdornment>
                  ),
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton
                        edge="end"
                        onClick={() => setShowPassword((current) => !current)}
                        aria-label={t('auth:togglePassword')}
                      >
                        {showPassword ? <VisibilityOffRoundedIcon /> : <VisibilityRoundedIcon />}
                      </IconButton>
                    </InputAdornment>
                  ),
                },
              }}
            />
          )}
        />
        <Button type="submit" size="large" variant="contained" disabled={loginMutation.isPending}>
          {loginMutation.isPending ? t('auth:signingIn') : t('auth:signIn')}
        </Button>
      </Stack>

      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1.5}
        sx={{ justifyContent: 'space-between' }}
      >
        <MuiLink component={Link} to="/activate" underline="hover" sx={{ fontWeight: 650 }}>
          {t('auth:activateAccount')}
        </MuiLink>
        <MuiLink component={Link} to="/forgot-password" underline="hover" sx={{ fontWeight: 650 }}>
          {t('auth:forgotPassword')}
        </MuiLink>
      </Stack>

      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', color: 'text.secondary' }}>
        <ShieldOutlinedIcon fontSize="small" color="primary" />
        <Typography variant="caption">{t('auth:secureSession')}</Typography>
      </Stack>
    </AuthShell>
  );
}
