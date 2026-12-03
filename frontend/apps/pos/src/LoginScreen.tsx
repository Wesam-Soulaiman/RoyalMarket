import LanguageRoundedIcon from '@mui/icons-material/LanguageRounded';
import LockRoundedIcon from '@mui/icons-material/LockRounded';
import PhoneIphoneRoundedIcon from '@mui/icons-material/PhoneIphoneRounded';
import PointOfSaleRoundedIcon from '@mui/icons-material/PointOfSaleRounded';
import {
  Alert,
  Box,
  Button,
  IconButton,
  InputAdornment,
  Paper,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { authApi, normalizeApiError } from '@royalmarket/api-client';
import { useMutation } from '@tanstack/react-query';
import { useMemo, useState, type FormEvent } from 'react';

import { tr, type POSLanguage } from '@/language';

interface LoginScreenProps {
  language: POSLanguage;
  onLanguageChange: (language: POSLanguage) => void;
  onSignedIn: () => void;
}

export function LoginScreen({ language, onLanguageChange, onSignedIn }: LoginScreenProps) {
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const login = useMutation({
    mutationFn: () => authApi.login(phone.trim(), password),
    onSuccess: onSignedIn,
  });
  const error = useMemo(() => (login.error ? normalizeApiError(login.error) : null), [login.error]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!phone.trim() || !password) return;
    login.mutate();
  };

  return (
    <Box className="login-screen">
      <Box className="login-brand-panel">
        <div className="brand-orbit brand-orbit--one" />
        <div className="brand-orbit brand-orbit--two" />
        <PointOfSaleRoundedIcon sx={{ fontSize: 72 }} />
        <Typography variant="h3">Royal Market</Typography>
        <Typography className="login-brand-subtitle">
          {tr(language, 'نقطة بيع سريعة ومتصلة بالمخزون', 'Fast checkout connected to live stock')}
        </Typography>
      </Box>
      <Paper component="main" className="login-card" elevation={0}>
        <IconButton
          className="language-button"
          aria-label={tr(language, 'تغيير اللغة', 'Change language')}
          onClick={() => onLanguageChange(language === 'ar' ? 'en' : 'ar')}
        >
          <LanguageRoundedIcon />
        </IconButton>
        <Stack spacing={0.75} sx={{ mb: 3 }}>
          <Typography variant="h4">{tr(language, 'تسجيل دخول الكاشير', 'POS sign in')}</Typography>
          <Typography color="text.secondary">
            {tr(
              language,
              'استخدم رقم الموظف وكلمة المرور المعتادة.',
              'Use your employee phone and password.',
            )}
          </Typography>
        </Stack>
        {error ? <Alert severity="error">{error.message}</Alert> : null}
        <Stack component="form" spacing={2} onSubmit={submit} sx={{ mt: 2 }}>
          <TextField
            autoFocus
            dir="ltr"
            label={tr(language, 'رقم الهاتف', 'Phone number')}
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            autoComplete="tel"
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
          <TextField
            label={tr(language, 'كلمة المرور', 'Password')}
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            slotProps={{
              input: {
                startAdornment: (
                  <InputAdornment position="start">
                    <LockRoundedIcon fontSize="small" />
                  </InputAdornment>
                ),
              },
            }}
          />
          <Button type="submit" variant="contained" size="large" disabled={login.isPending}>
            {login.isPending
              ? tr(language, 'جارٍ الدخول…', 'Signing in…')
              : tr(language, 'دخول إلى الكاشير', 'Open POS')}
          </Button>
        </Stack>
      </Paper>
    </Box>
  );
}
