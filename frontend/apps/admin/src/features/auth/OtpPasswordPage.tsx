import { zodResolver } from '@hookform/resolvers/zod';
import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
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
import { authApi, normalizeApiError, type OtpChallenge } from '@royalmarket/api-client';
import { useMutation } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { z } from 'zod';

import { AuthShell } from '@/features/auth/AuthShell';

const phoneSchema = z.object({
  phoneNumber: z.string().regex(/^\+[1-9]\d{7,14}$/),
});
const passwordSchema = z
  .object({
    code: z.string().regex(/^\d{6}$/),
    password: z.string().min(8),
    confirmPassword: z.string().min(8),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ['confirmPassword'],
    message: 'passwordMismatch',
  });

type PhoneValues = z.infer<typeof phoneSchema>;
type PasswordValues = z.infer<typeof passwordSchema>;
type FlowMode = 'activation' | 'reset';

interface OtpPasswordPageProps {
  mode: FlowMode;
}

interface ActiveChallenge extends OtpChallenge {
  phoneNumber: string;
}

export default function OtpPasswordPage({ mode }: OtpPasswordPageProps) {
  const { t, i18n } = useTranslation(['auth', 'common']);
  const [challenge, setChallenge] = useState<ActiveChallenge | null>(null);
  const [secondsUntilResend, setSecondsUntilResend] = useState(0);
  const [showPassword, setShowPassword] = useState(false);
  const [completed, setCompleted] = useState(false);
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const phoneForm = useForm<PhoneValues>({
    resolver: zodResolver(phoneSchema),
    defaultValues: { phoneNumber: '' },
  });
  const passwordForm = useForm<PasswordValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { code: '', password: '', confirmPassword: '' },
  });

  const requestMutation = useMutation({
    mutationFn: ({ phoneNumber }: PhoneValues) =>
      mode === 'activation'
        ? authApi.requestActivationOtp(phoneNumber, language)
        : authApi.requestPasswordResetOtp(phoneNumber, language),
    onSuccess: (result, values) => {
      setChallenge({ ...result, phoneNumber: values.phoneNumber });
      setSecondsUntilResend(result.resend_after);
      passwordForm.reset();
    },
  });
  const completeMutation = useMutation({
    mutationFn: ({ code, password }: PasswordValues) => {
      if (!challenge) throw new Error('Missing OTP challenge.');
      return mode === 'activation'
        ? authApi.completeActivation(challenge.challenge_id, code, password)
        : authApi.completePasswordReset(challenge.challenge_id, code, password);
    },
    onSuccess: () => setCompleted(true),
  });

  useEffect(() => {
    if (secondsUntilResend <= 0) return;
    const timer = window.setInterval(() => {
      setSecondsUntilResend((current) => Math.max(0, current - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [secondsUntilResend]);

  const normalizedError = useMemo(() => {
    const error = requestMutation.error ?? completeMutation.error;
    return error ? normalizeApiError(error) : null;
  }, [completeMutation.error, requestMutation.error]);
  const errorMessage = normalizedError
    ? t(
        normalizedError.code === 'otp_invalid_or_expired'
          ? 'auth:invalidOtp'
          : normalizedError.code === 'otp_rate_limited'
            ? 'auth:rateLimited'
            : normalizedError.code === 'otp_service_unavailable'
              ? 'auth:serviceUnavailable'
              : normalizedError.code === 'account_already_activated'
                ? 'auth:accountAlreadyActivated'
                : 'auth:genericError',
      )
    : null;

  const title = t(mode === 'activation' ? 'auth:activationTitle' : 'auth:resetTitle');
  const subtitle = challenge
    ? t('auth:codeAndPasswordSubtitle', { phone: challenge.phoneNumber })
    : t(mode === 'activation' ? 'auth:activationSubtitle' : 'auth:resetSubtitle');

  const resend = () => {
    if (!challenge || secondsUntilResend > 0) return;
    requestMutation.mutate({ phoneNumber: challenge.phoneNumber });
  };

  return (
    <AuthShell
      title={completed ? t('auth:operationComplete') : title}
      subtitle={completed ? t('auth:signInWithNewPassword') : subtitle}
      footer={
        !completed && (
          <MuiLink component={Link} to="/login" underline="hover" sx={{ fontWeight: 650 }}>
            {t('auth:backToLogin')}
          </MuiLink>
        )
      }
    >
      {errorMessage && <Alert severity="error">{errorMessage}</Alert>}

      {completed ? (
        <Stack spacing={2.5} sx={{ alignItems: 'center', textAlign: 'center' }}>
          <CheckCircleRoundedIcon color="success" sx={{ fontSize: 64 }} />
          <Typography>
            {t(mode === 'activation' ? 'auth:activationSuccess' : 'auth:resetSuccess')}
          </Typography>
          <Button component={Link} to="/login" variant="contained" size="large" fullWidth>
            {t('auth:goToLogin')}
          </Button>
        </Stack>
      ) : !challenge ? (
        <Stack
          component="form"
          noValidate
          spacing={2.25}
          onSubmit={(event) => {
            void phoneForm.handleSubmit((values) => requestMutation.mutate(values))(event);
          }}
        >
          <Controller
            name="phoneNumber"
            control={phoneForm.control}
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
          <Button
            type="submit"
            size="large"
            variant="contained"
            disabled={requestMutation.isPending}
          >
            {requestMutation.isPending ? t('auth:sending') : t('auth:sendCode')}
          </Button>
        </Stack>
      ) : (
        <Stack
          component="form"
          noValidate
          spacing={2.25}
          onSubmit={(event) => {
            void passwordForm.handleSubmit((values) => completeMutation.mutate(values))(event);
          }}
        >
          <Controller
            name="code"
            control={passwordForm.control}
            render={({ field, fieldState }) => (
              <TextField
                {...field}
                autoFocus
                dir="ltr"
                label={t('auth:codeLabel')}
                inputMode="numeric"
                autoComplete="one-time-code"
                error={fieldState.invalid}
                helperText={fieldState.invalid ? t('auth:invalidCode') : ' '}
                onChange={(event) =>
                  field.onChange(event.target.value.replace(/\D/g, '').slice(0, 6))
                }
                slotProps={{
                  htmlInput: {
                    maxLength: 6,
                    style: { letterSpacing: '0.45em', textAlign: 'center' },
                  },
                }}
              />
            )}
          />
          <Controller
            name="password"
            control={passwordForm.control}
            render={({ field, fieldState }) => (
              <TextField
                {...field}
                label={t('auth:newPasswordLabel')}
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                error={fieldState.invalid}
                helperText={fieldState.invalid ? t('auth:passwordRequirements') : ' '}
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
          <Controller
            name="confirmPassword"
            control={passwordForm.control}
            render={({ field, fieldState }) => (
              <TextField
                {...field}
                label={t('auth:confirmPasswordLabel')}
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                error={fieldState.invalid}
                helperText={fieldState.invalid ? t('auth:passwordMismatch') : ' '}
              />
            )}
          />
          <Button
            type="submit"
            size="large"
            variant="contained"
            disabled={completeMutation.isPending}
          >
            {completeMutation.isPending ? t('auth:saving') : t('auth:savePassword')}
          </Button>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1}
            sx={{ justifyContent: 'space-between' }}
          >
            <Button color="inherit" onClick={() => setChallenge(null)}>
              {t('auth:changePhone')}
            </Button>
            <Button
              color="primary"
              onClick={resend}
              disabled={secondsUntilResend > 0 || requestMutation.isPending}
            >
              {secondsUntilResend > 0
                ? t('auth:resendIn', { seconds: secondsUntilResend })
                : t('auth:resend')}
            </Button>
          </Stack>
        </Stack>
      )}
    </AuthShell>
  );
}
