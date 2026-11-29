import CheckCircleRoundedIcon from '@mui/icons-material/CheckCircleRounded';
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
import { authApi, normalizeApiError, type OtpChallenge } from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { AuthShell } from '@/features/auth/AuthShell';
import { OtpInput } from '@/features/auth/OtpInput';
import {
  createCustomerSession,
  customerSessionQueryKey,
  type CustomerSession,
} from '@/features/auth/useCustomerAuth';

type FlowMode = 'activation' | 'reset';
type FlowStep = 'phone' | 'code' | 'password' | 'success';

interface OtpPasswordPageProps {
  mode: FlowMode;
}

interface ActiveChallenge extends OtpChallenge {
  phoneNumber: string;
}

const phonePattern = /^\+[1-9]\d{7,14}$/;

export function OtpPasswordPage({ mode }: OtpPasswordPageProps) {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const [step, setStep] = useState<FlowStep>('phone');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [challenge, setChallenge] = useState<ActiveChallenge | null>(null);
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [secondsUntilResend, setSecondsUntilResend] = useState(0);
  const [validationError, setValidationError] = useState('');
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';

  const requestMutation = useMutation({
    mutationFn: (phone: string) =>
      mode === 'activation'
        ? authApi.requestActivationOtp(phone, language)
        : authApi.requestPasswordResetOtp(phone, language),
    onSuccess: (result, phone) => {
      setChallenge({ ...result, phoneNumber: phone });
      setSecondsUntilResend(result.resend_after);
      setCode('');
      setValidationError('');
      setStep('code');
    },
  });

  const completeMutation = useMutation({
    mutationFn: async (): Promise<CustomerSession | null> => {
      if (!challenge) throw new Error('OTP challenge is missing.');
      if (mode === 'activation') {
        await authApi.completeActivation(challenge.challenge_id, code, password);
        return createCustomerSession(challenge.phoneNumber, password);
      }
      await authApi.completePasswordReset(challenge.challenge_id, code, password);
      return null;
    },
    onSuccess: (session) => {
      if (session) queryClient.setQueryData(customerSessionQueryKey, session);
      setValidationError('');
      setStep('success');
    },
    onError: (error) => {
      if (normalizeApiError(error).code === 'otp_invalid_or_expired') setStep('code');
    },
  });

  useEffect(() => {
    if (secondsUntilResend <= 0) return;
    const timer = window.setInterval(() => {
      setSecondsUntilResend((current) => Math.max(0, current - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [secondsUntilResend]);

  const currentError = requestMutation.error ?? completeMutation.error;
  const apiError = useMemo(
    () => (currentError ? normalizeApiError(currentError) : null),
    [currentError],
  );
  const errorMessage = apiError
    ? t(
        apiError.code === 'otp_invalid_or_expired'
          ? 'auth.invalidOtp'
          : apiError.code === 'otp_rate_limited'
            ? 'auth.rateLimited'
            : apiError.code === 'otp_service_unavailable'
              ? 'auth.otpUnavailable'
              : apiError.code === 'account_already_activated'
                ? 'auth.alreadyActivated'
                : apiError.fields.new_password?.length
                  ? 'auth.passwordRejected'
                  : 'auth.genericError',
      )
    : validationError;

  const requestCode = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    requestMutation.reset();
    completeMutation.reset();
    const normalizedPhone = phoneNumber.replace(/\s/g, '');
    if (!phonePattern.test(normalizedPhone)) {
      setValidationError(t('auth.invalidPhone'));
      return;
    }
    setPhoneNumber(normalizedPhone);
    setValidationError('');
    requestMutation.mutate(normalizedPhone);
  };

  const acceptCode = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    completeMutation.reset();
    if (!/^\d{6}$/.test(code)) {
      setValidationError(t('auth.invalidCode'));
      return;
    }
    setValidationError('');
    setStep('password');
  };

  const complete = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    completeMutation.reset();
    if (password.length < 8 || password.length > 128 || /^\d+$/.test(password)) {
      setValidationError(t('auth.passwordRequirements'));
      return;
    }
    if (password !== confirmPassword) {
      setValidationError(t('auth.passwordMismatch'));
      return;
    }
    setValidationError('');
    completeMutation.mutate();
  };

  const resend = () => {
    if (!challenge || requestMutation.isPending || secondsUntilResend > 0) return;
    requestMutation.reset();
    completeMutation.reset();
    requestMutation.mutate(challenge.phoneNumber);
  };

  const changePhone = () => {
    requestMutation.reset();
    completeMutation.reset();
    setChallenge(null);
    setCode('');
    setPassword('');
    setConfirmPassword('');
    setValidationError('');
    setStep('phone');
  };

  const title =
    step === 'success'
      ? t('auth.successTitle')
      : mode === 'activation'
        ? t('auth.activationTitle')
        : t('auth.resetTitle');
  const subtitle =
    step === 'success'
      ? t(mode === 'activation' ? 'auth.activationSuccess' : 'auth.resetSuccess')
      : step === 'phone'
        ? t(mode === 'activation' ? 'auth.activationSubtitle' : 'auth.resetSubtitle')
        : step === 'code'
          ? t('auth.codeSubtitle')
          : t('auth.passwordSubtitle');

  return (
    <AuthShell
      title={title}
      subtitle={subtitle}
      footer={
        step !== 'success' ? (
          <p className="auth-footer-text">
            <Link to="/login">{t('auth.backToLogin')}</Link>
          </p>
        ) : undefined
      }
    >
      {step !== 'success' && (
        <ol className="auth-steps" aria-label={t('auth.stepsLabel')}>
          {(['phone', 'code', 'password'] as const).map((item, index) => {
            const activeIndex = ['phone', 'code', 'password'].indexOf(step);
            const state = index < activeIndex ? 'done' : index === activeIndex ? 'active' : '';
            return (
              <li key={item} className={state}>
                <span>{index + 1}</span>
                <small>{t(`auth.step.${item}`)}</small>
              </li>
            );
          })}
        </ol>
      )}

      {errorMessage && <Alert severity="error">{errorMessage}</Alert>}

      {step === 'phone' && (
        <form className="auth-form" onSubmit={requestCode} noValidate>
          <TextField
            autoFocus
            fullWidth
            dir="ltr"
            label={t('auth.phoneLabel')}
            placeholder="+963 9xx xxx xxx"
            value={phoneNumber}
            onChange={(event) => setPhoneNumber(event.target.value)}
            autoComplete="tel"
            helperText={t('auth.phoneHint')}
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
          <Button
            type="submit"
            variant="contained"
            size="large"
            disabled={requestMutation.isPending}
          >
            {requestMutation.isPending ? (
              <CircularProgress size={23} color="inherit" />
            ) : (
              t('auth.sendCode')
            )}
          </Button>
        </form>
      )}

      {step === 'code' && challenge && (
        <form className="auth-form auth-code-form" onSubmit={acceptCode} noValidate>
          <div className="auth-code-sent">
            <span>{t('auth.codeSent')}</span>
            <strong dir="ltr">{challenge.phoneNumber}</strong>
          </div>
          <OtpInput
            value={code}
            onChange={(value) => {
              setCode(value);
              setValidationError('');
              completeMutation.reset();
            }}
            label={(position) => t('auth.codeDigit', { position })}
            disabled={completeMutation.isPending}
            error={apiError?.code === 'otp_invalid_or_expired'}
          />
          <p className="auth-code-hint">{t('auth.codeHint')}</p>
          <Button type="submit" variant="contained" size="large">
            {t('auth.verifyCode')}
          </Button>
          <div className="auth-inline-actions">
            <button type="button" onClick={changePhone}>
              {t('auth.changePhone')}
            </button>
            <button
              type="button"
              onClick={resend}
              disabled={secondsUntilResend > 0 || requestMutation.isPending}
            >
              {secondsUntilResend > 0
                ? t('auth.resendIn', { seconds: secondsUntilResend })
                : t('auth.resend')}
            </button>
          </div>
        </form>
      )}

      {step === 'password' && (
        <form className="auth-form" onSubmit={complete} noValidate>
          <TextField
            autoFocus
            fullWidth
            label={t('auth.newPassword')}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            helperText={t('auth.passwordRequirements')}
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
                      edge="end"
                      onClick={() => setShowPassword((current) => !current)}
                      aria-label={t('auth.togglePassword')}
                    >
                      {showPassword ? <VisibilityOffRoundedIcon /> : <VisibilityRoundedIcon />}
                    </IconButton>
                  </InputAdornment>
                ),
              },
            }}
          />
          <TextField
            fullWidth
            label={t('auth.confirmPassword')}
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
          />
          <Button
            type="submit"
            variant="contained"
            size="large"
            disabled={completeMutation.isPending}
          >
            {completeMutation.isPending ? (
              <CircularProgress size={23} color="inherit" />
            ) : mode === 'activation' ? (
              t('auth.createAndLogin')
            ) : (
              t('auth.savePassword')
            )}
          </Button>
          <Button color="inherit" onClick={() => setStep('code')}>
            {t('auth.backToCode')}
          </Button>
        </form>
      )}

      {step === 'success' && (
        <div className="auth-success">
          <span>
            <CheckCircleRoundedIcon />
          </span>
          <p>
            {t(mode === 'activation' ? 'auth.activationSuccessDetail' : 'auth.resetSuccessDetail')}
          </p>
          <Button
            component={Link}
            to={mode === 'activation' ? '/account' : '/login'}
            variant="contained"
            size="large"
            fullWidth
          >
            {t(mode === 'activation' ? 'auth.goToAccount' : 'auth.goToLogin')}
          </Button>
        </div>
      )}
    </AuthShell>
  );
}
