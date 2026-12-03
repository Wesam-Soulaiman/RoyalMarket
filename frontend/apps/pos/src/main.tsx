/* eslint-disable react-refresh/only-export-components */
import { CacheProvider } from '@emotion/react';
import createCache, { type StylisPlugin } from '@emotion/cache';
import { CssBaseline, ThemeProvider, createTheme } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { prefixer } from 'stylis';
import rtlPlugin from 'stylis-plugin-rtl';

import App from '@/App';
import type { POSLanguage } from '@/language';
import '@/styles.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
    mutations: { retry: 0 },
  },
});

function Root() {
  const [language, setLanguage] = useState<POSLanguage>(() =>
    localStorage.getItem('royalmarket-pos-language') === 'en' ? 'en' : 'ar',
  );
  const isRtl = language === 'ar';
  const direction = isRtl ? 'rtl' : 'ltr';
  const stylisPlugins = useMemo<StylisPlugin[]>(
    () => (isRtl ? [prefixer, rtlPlugin] : [prefixer]),
    [isRtl],
  );
  const cache = useMemo(
    () =>
      createCache({
        key: isRtl ? 'royal-pos-rtl' : 'royal-pos-ltr',
        stylisPlugins,
      }),
    [isRtl, stylisPlugins],
  );
  const theme = useMemo(
    () =>
      createTheme({
        direction,
        palette: {
          primary: { main: '#0F8A7E', dark: '#08665E', light: '#D9F3EF' },
          secondary: { main: '#F59E0B' },
          background: { default: '#EEF2F4', paper: '#FFFFFF' },
          text: { primary: '#102A2A', secondary: '#607070' },
          success: { main: '#21865D' },
          error: { main: '#CE4F4F' },
        },
        shape: { borderRadius: 14 },
        typography: {
          fontFamily: isRtl
            ? "'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif"
            : "Outfit, 'Segoe UI', Arial, sans-serif",
          button: { textTransform: 'none', fontWeight: 750 },
          h4: { fontWeight: 800 },
          h5: { fontWeight: 750 },
          h6: { fontWeight: 750 },
        },
        components: {
          MuiButton: {
            defaultProps: { disableElevation: true },
            styleOverrides: { root: { minHeight: 44, borderRadius: 12 } },
          },
          MuiTextField: { defaultProps: { size: 'small', fullWidth: true } },
          MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' } } },
        },
      }),
    [direction, isRtl],
  );

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = direction;
    localStorage.setItem('royalmarket-pos-language', language);
  }, [direction, language]);

  return (
    <CacheProvider value={cache}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <QueryClientProvider client={queryClient}>
          <App language={language} onLanguageChange={setLanguage} />
        </QueryClientProvider>
      </ThemeProvider>
    </CacheProvider>
  );
}

const root = document.getElementById('root');
if (!root) throw new Error('Root element was not found.');

createRoot(root).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
