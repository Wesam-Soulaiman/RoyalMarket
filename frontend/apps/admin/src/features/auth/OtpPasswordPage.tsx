import { zodResolver } from '@hookform/resolvers/zod';
import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import VisibilityOffRoundedIcon from '@mui/icons-material/VisibilityOffRounded';
import VisibilityRoundedIcon from '@mui/icons-material/VisibilityRounded';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  FormHelperText,
  IconButton,
  InputAdornment,
  Link as MuiLink,
  Stack,
  Step,
  StepLabel,
  Stepper,
  TextField,
  Typography,
} from '@mui/material';
import { alpha } from '@mui/material/styles';
import { authApi, normalizeApiError, type OtpChallenge } from '@royalmarket/api-client';
import { useMutation } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { z } from 'zod';

import { AuthShell } from '@/features/auth/AuthShell';
import { OtpInput } from '@/features/auth/OtpInput';

const phoneSchema = z.object({
  phoneNumber: z.string().regex(/^\+[1-9]\d{7,14}$/),
});

const otpSchema = z.object({
  code: z.string().regex(/^\d{6}$/, 'invalidCode'),
});

const newPasswordSchema = z
  .object({
    password: z
      .string()
      .min(8, 'passwordRequirements')
      .max(128, 'passwordRequirements')
      .refine((value) => !/^\d+$/.test(value), 'passwordRequirements'),
    confirmPassword: z.string().min(1, 'passwordMismatch'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ['confirmPassword'],
    message: 'passwordMismatch',
  });

type PhoneValues = z.infer<typeof phoneSchema>;
type OtpValues = z.infer<typeof otpSchema>;
type NewPasswordValues = z.infer<typeof newPasswordSchema>;
type FlowMode = 'activation' | 'reset';
type FlowStep = 'phone' | 'otp' | 'password' | 'success';

interface OtpPasswordPageProps {
  mode: FlowMode;
}

interface ActiveChallenge extends OtpChallenge {
  phoneNumber: string;
}

const flowSteps: Exclude<FlowStep, 'success'>[] = ['phone', 'otp', 'password'];

export default function OtpPasswordPage({ mode }: OtpPasswordPageProps) {
  const { t, i18n } = useTranslation(['auth', 'common']);
  const [step, setStep] = useState<FlowStep>('phone');
  const [challenge, setChallenge] = useState<ActiveChallenge | null>(null);
  const [verifiedCode, setVerifiedCode] = useState('');
  const [secondsUntilResend, setSecondsUntilResend] = useState(0);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';

  const phoneForm = useForm<PhoneValues>({
    resolver: zodResolver(phoneSchema),
    defaultValues: { phoneNumber: '' },
  });
  const otpForm = useForm<OtpValues>({
    resolver: zodResolver(otpSchema),
    defaultValues: { code: '' },
  });
  const passwordForm = useForm<NewPasswordValues>({
    resolver: zodResolver(newPasswordSchema),
    defaultValues: { password: '', confirmPassword: '' },
  });

  const requestMutation = useMutation({
    mutationFn: ({ phoneNumber }: PhoneValues) =>
      mode === 'activation'
        ? authApi.requestActivationOtp(phoneNumber, language)
        : authApi.requestPasswordResetOtp(phoneNumber, language),
    onSuccess: (result, values) => {
      setChallenge({ ...result, phoneNumber: values.phoneNumber });
      setSecondsUntilResend(result.resend_after);
      setVerifiedCode('');
      otpForm.reset();
      passwordForm.reset();
      setStep('otp');
    },
  });

  const completeMutation = useMutation({
    mutationFn: ({ password }: NewPasswordValues) => {
      if (!challenge || !verifiedCode) throw new Error('Missing OTP challenge.');
      return mode === 'activation'
        ? authApi.completeActivation(challenge.challenge_id, verifiedCode, password)
        : authApi.completePasswordReset(challenge.challenge_id, verifiedCode, password);
    },
    onSuccess: () => setStep('success'),
    onError: (error) => {
      const normalizedError = normalizeApiError(error);
      if (normalizedError.code === 'otp_invalid_or_expired') {
        otpForm.setError('code', { type: 'server', message: 'invalidOtp' });
        setStep('otp');
      } else if (normalizedError.fields.new_password?.length) {
        passwordForm.setError('password', { type: 'server', message: 'passwordRejected' });
      }
    },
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
        normalizedError.fields.new_password?.length
          ? 'auth:passwordRejected'
          : normalizedError.code === 'otp_invalid_or_expired'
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

  const activeStep = step === 'success' ? flowSteps.length : flowSteps.indexOf(step);
  const title = t(
    step === 'success'
      ? 'auth:operationComplete'
      : mode === 'activation'
        ? 'auth:activationTitle'
        : 'auth:resetTitle',
  );
  const subtitle =
    step === 'success'
      ? t('auth:signInWithNewPassword')
      : step === 'phone'
        ? t(mode === 'activation' ? 'auth:activationSubtitle' : 'auth:resetSubtitle')
        : step === 'otp'
          ? t('auth:otpStepSubtitle')
          : t('auth:passwordStepSubtitle');

  const clearCompletionError = () => {
    if (completeMutation.isError) completeMutation.reset();
  };

  const changePhone = () => {
    requestMutation.reset();
    completeMutation.reset();
    setChallenge(null);
    setVerifiedCode('');
    setStep('phone');
    otpForm.reset();
    passwordForm.reset();
  };

  const resend = () => {
    if (!challenge || secondsUntilResend > 0 || requestMutation.isPending) return;
    requestMutation.reset();
    requestMutation.mutate({ phoneNumber: challenge.phoneNumber });
  };

  return (
    <AuthShell
      title={title}
      subtitle={subtitle}
      footer={
        step !== 'success' && (
          <MuiLink component={Link} to="/login" underline="hover" sx={{ fontWeight: 650 }}>
            {t('auth:backToLogin')}
          </MuiLink>
        )
      }
    >
      {step !== 'success' && (
        <Stepper activeStep={activeStep} alternativeLabel>
          <Step>
            <StepLabel>{t('auth:stepPhone')}</StepLabel>
          </Step>
          <Step>
            <StepLabel>{t('auth:stepCode')}</StepLabel>
          </Step>
          <Step>
            <StepLabel>{t('auth:stepPassword')}</StepLabel>
          </Step>
        </Stepper>
      )}

      {errorMessage && <Alert severity="error">{errorMessage}</Alert>}

      {step === 'phone' && (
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
            {requestMutation.isPending ? (
              <CircularProgress size={24} color="inherit" />
            ) : (
              t('auth:sendCode')
            )}
          </Button>
        </Stack>
      )}

      {step === 'otp' && challenge && (
        <Stack
          component="form"
          noValidate
          spacing={2.25}
          onSubmit={(event) => {
            void otpForm.handleSubmit(({ code }) => {
              setVerifiedCode(code);
              clearCompletionError();
              passwordForm.clearErrors();
              setStep('password');
            })(event);
          }}
        >
          <Alert severity="info">
            {t('auth:otpSentTo')}{' '}
            <Typography component="span" sx={{ fontWeight: 800 }} dir="ltr">
              {challenge.phoneNumber}
            </Typography>
          </Alert>

          <Controller
            name="code"
            control={otpForm.control}
            render={({ field, fieldState }) => (
              <Stack spacing={1}>
                <OtpInput
                  value={field.value}
                  onChange={(value) => {
                    field.onChange(value);
                    otpForm.clearErrors('code');
                    clearCompletionError();
                  }}
                  getDigitLabel={(position) => t('auth:codeDigitLabel', { position })}
                  autoFocus
                  disabled={completeMutation.isPending}
                  error={fieldState.invalid}
                />
                <FormHelperText
                  error={fieldState.invalid}
                  sx={{ textAlign: 'center', minHeight: 20 }}
                >
                  {fieldState.error?.message
                    ? t(`auth:${fieldState.error.message}`)
                    : t('auth:codeHint')}
                </FormHelperText>
              </Stack>
            )}
          />

          <Button type="submit" size="large" variant="contained">
            {t('auth:verifyCode')}
          </Button>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1}
            sx={{ justifyContent: 'space-between' }}
          >
            <Button color="inherit" onClick={changePhone}>
              {t('auth:changePhone')}
            </Button>
            <Button
              color="primary"
              onClick={resend}
              disabled={secondsUntilResend > 0 || requestMutation.isPending}
            >
              {requestMutation.isPending
                ? t('auth:sending')
                : secondsUntilResend > 0
                  ? t('auth:resendIn', { seconds: secondsUntilResend })
                  : t('auth:resend')}
            </Button>
          </Stack>
        </Stack>
      )}

      {step === 'password' && (
        <Stack
          component="form"
          noValidate
          spacing={2.25}
          onSubmit={(event) => {
            void passwordForm.handleSubmit((values) => completeMutation.mutate(values))(event);
          }}
        >
          <Controller
            name="password"
            control={passwordForm.control}
            render={({ field, fieldState }) => (
              <TextField
                {...field}
                autoFocus
                label={t('auth:newPasswordLabel')}
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                error={fieldState.invalid}
                helperText={
                  fieldState.error?.message
                    ? t(`auth:${fieldState.error.message}`)
                    : t('auth:passwordRequirements')
                }
                onChange={(event) => {
                  field.onChange(event);
                  passwordForm.clearErrors('password');
                  clearCompletionError();
                }}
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
                type={showConfirmPassword ? 'text' : 'password'}
                autoComplete="new-password"
                error={fieldState.invalid}
                helperText={fieldState.error?.message ? t(`auth:${fieldState.error.message}`) : ' '}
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
                          onClick={() => setShowConfirmPassword((current) => !current)}
                          aria-label={t('auth:togglePassword')}
                        >
                          {showConfirmPassword ? (
                            <VisibilityOffRoundedIcon />
                          ) : (
                            <VisibilityRoundedIcon />
                          )}
                        </IconButton>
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
            disabled={completeMutation.isPending}
          >
            {completeMutation.isPending ? (
              <CircularProgress size={24} color="inherit" />
            ) : (
              t('auth:savePassword')
            )}
          </Button>
          <Button
            color="inherit"
            onClick={() => {
              clearCompletionError();
              setStep('otp');
            }}
          >
            {t('auth:backToCode')}
          </Button>
        </Stack>
      )}

      {step === 'success' && (
        <Stack spacing={2.5} sx={{ alignItems: 'center', textAlign: 'center' }}>
          <Box
            sx={(theme) => ({
              width: 74,
              height: 74,
              borderRadius: '50%',
              display: 'grid',
              placeItems: 'center',
              color: theme.palette.success.contrastText,
              bgcolor: 'success.main',
              boxShadow: `0 20px 45px ${alpha(theme.palette.success.main, 0.25)}`,
            })}
          >
            <CheckCircleRoundedIcon fontSize="large" />
          </Box>
          <Typography>
            {t(mode === 'activation' ? 'auth:activationSuccess' : 'auth:resetSuccess')}
          </Typography>
          <Button component={Link} to="/login" variant="contained" size="large" fullWidth>
            {t('auth:goToLogin')}
          </Button>
        </Stack>
      )}
    </AuthShell>
  );
}
