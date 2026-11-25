import { zodResolver } from '@hookform/resolvers/zod';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Container,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { authApi, normalizeApiError, type OtpChallenge } from '@royalmarket/api-client';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { z } from 'zod';

import { BrandMark } from '@/components/BrandMark';
import { colors } from '@/app/theme';
import { authQueryKey } from '@/features/auth/useAuth';

const phoneSchema = z.object({
  phoneNumber: z.string().regex(/^\+[1-9]\d{7,14}$/),
});

const otpSchema = z.object({
  code: z.string().regex(/^\d{6}$/),
});

type PhoneValues = z.infer<typeof phoneSchema>;
type OtpValues = z.infer<typeof otpSchema>;

interface ActiveChallenge extends OtpChallenge {
  phoneNumber: string;
}

export default function LoginPage() {
  const { t, i18n } = useTranslation(['auth', 'common']);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [challenge, setChallenge] = useState<ActiveChallenge | null>(null);
  const [secondsUntilResend, setSecondsUntilResend] = useState(0);

  const phoneForm = useForm<PhoneValues>({
    resolver: zodResolver(phoneSchema),
    defaultValues: { phoneNumber: '' },
  });
  const otpForm = useForm<OtpValues>({
    resolver: zodResolver(otpSchema),
    defaultValues: { code: '' },
  });

  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';
  const requestOtp = useMutation({
    mutationFn: ({ phoneNumber }: PhoneValues) => authApi.requestOtp(phoneNumber, language),
    onSuccess: (result, values) => {
      setChallenge({ ...result, phoneNumber: values.phoneNumber });
      setSecondsUntilResend(result.resend_after);
      otpForm.reset();
    },
  });
  const verifyOtp = useMutation({
    mutationFn: ({ code }: OtpValues) => {
      if (!challenge) throw new Error('Missing OTP challenge.');
      return authApi.verifyOtp(challenge.challenge_id, code);
    },
    onSuccess: (user) => {
      queryClient.setQueryData(authQueryKey, user);
      void navigate('/', { replace: true });
    },
  });

  useEffect(() => {
    if (secondsUntilResend <= 0) return;
    const timer = window.setInterval(() => {
      setSecondsUntilResend((current) => Math.max(0, current - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [secondsUntilResend]);

  const activeError = requestOtp.error ?? verifyOtp.error;
  const errorMessage = useMemo(() => {
    if (!activeError) return null;
    const normalized = normalizeApiError(activeError);
    if (normalized.code === 'otp_invalid_or_expired') return t('auth:invalidOtp');
    if (normalized.code === 'otp_rate_limited') return t('auth:rateLimited');
    if (normalized.code === 'otp_service_unavailable') return t('auth:serviceUnavailable');
    return t('auth:genericError');
  }, [activeError, t]);

  const changeLanguage = () => {
    void i18n.changeLanguage(language === 'ar' ? 'en' : 'ar');
  };

  const resend = () => {
    if (!challenge || secondsUntilResend > 0) return;
    requestOtp.mutate({ phoneNumber: challenge.phoneNumber });
  };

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
        background:
          'radial-gradient(circle at 10% 10%, rgba(34,179,164,.15), transparent 34%), radial-gradient(circle at 90% 86%, rgba(232,163,61,.10), transparent 26%), #F2F5F5',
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
          border: '58px solid rgba(34,179,164,.07)',
        }}
      />
      <Container maxWidth="sm" sx={{ position: 'relative' }}>
        <Stack spacing={3} sx={{ alignItems: 'center' }}>
          <Stack
            direction="row"
            sx={{ justifyContent: 'space-between', width: '100%', alignItems: 'center' }}
          >
            <BrandMark />
            <IconButton
              onClick={changeLanguage}
              aria-label={t('common:switchLanguage')}
              sx={{ border: `1px solid ${colors.line}`, bgcolor: 'background.paper' }}
            >
              <Typography variant="caption" sx={{ fontWeight: 800 }}>
                {language === 'ar' ? 'EN' : 'ع'}
              </Typography>
            </IconButton>
          </Stack>

          <Card sx={{ width: '100%', borderRadius: 4, overflow: 'visible' }}>
            <CardContent sx={{ p: { xs: 3, sm: 4.5 }, '&:last-child': { pb: { xs: 3, sm: 4.5 } } }}>
              <Stack spacing={3}>
                <Box>
                  <Chip
                    icon={<LockOutlinedIcon />}
                    label={t('common:adminPanel')}
                    size="small"
                    sx={{ mb: 2, bgcolor: 'primary.light', color: 'primary.dark', fontWeight: 700 }}
                  />
                  <Typography variant="h1" component="h1">
                    {challenge ? t('auth:codeTitle') : t('auth:welcome')}
                  </Typography>
                  <Typography color="text.secondary" sx={{ mt: 1 }}>
                    {challenge
                      ? t('auth:codeSubtitle', { phone: challenge.phoneNumber })
                      : t('auth:subtitle')}
                  </Typography>
                </Box>

                {errorMessage && <Alert severity="error">{errorMessage}</Alert>}

                {!challenge ? (
                  <Box
                    component="form"
                    noValidate
                    onSubmit={(event) => {
                      void phoneForm.handleSubmit((values) => requestOtp.mutate(values))(event);
                    }}
                  >
                    <Stack spacing={2.25}>
                      <Controller
                        name="phoneNumber"
                        control={phoneForm.control}
                        render={({ field, fieldState }) => (
                          <TextField
                            {...field}
                            autoFocus
                            fullWidth
                            dir="ltr"
                            label={t('auth:phoneLabel')}
                            placeholder={t('auth:phonePlaceholder')}
                            autoComplete="tel"
                            error={fieldState.invalid}
                            helperText={
                              fieldState.invalid ? t('auth:invalidPhone') : t('auth:phoneHint')
                            }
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
                        disabled={requestOtp.isPending}
                      >
                        {requestOtp.isPending ? t('auth:sending') : t('auth:sendCode')}
                      </Button>
                    </Stack>
                  </Box>
                ) : (
                  <Box
                    component="form"
                    noValidate
                    onSubmit={(event) => {
                      void otpForm.handleSubmit((values) => verifyOtp.mutate(values))(event);
                    }}
                  >
                    <Stack spacing={2.25}>
                      <Controller
                        name="code"
                        control={otpForm.control}
                        render={({ field, fieldState }) => (
                          <TextField
                            {...field}
                            autoFocus
                            fullWidth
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
                      <Button
                        type="submit"
                        size="large"
                        variant="contained"
                        disabled={verifyOtp.isPending}
                      >
                        {verifyOtp.isPending ? t('auth:verifying') : t('auth:verify')}
                      </Button>
                      <Stack
                        direction={{ xs: 'column', sm: 'row' }}
                        spacing={1}
                        sx={{ justifyContent: 'center' }}
                      >
                        <Button color="inherit" onClick={() => setChallenge(null)}>
                          {t('auth:changePhone')}
                        </Button>
                        <Button
                          color="primary"
                          onClick={resend}
                          disabled={secondsUntilResend > 0 || requestOtp.isPending}
                        >
                          {secondsUntilResend > 0
                            ? t('auth:resendIn', { seconds: secondsUntilResend })
                            : t('auth:resend')}
                        </Button>
                      </Stack>
                    </Stack>
                  </Box>
                )}

                <Stack
                  direction="row"
                  spacing={1}
                  sx={{ alignItems: 'center', color: 'text.secondary' }}
                >
                  <ShieldOutlinedIcon fontSize="small" color="primary" />
                  <Typography variant="caption">{t('auth:secureSession')}</Typography>
                </Stack>
              </Stack>
            </CardContent>
          </Card>
        </Stack>
      </Container>
    </Box>
  );
}
