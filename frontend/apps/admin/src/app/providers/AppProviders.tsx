import { CacheProvider } from '@emotion/react';
import createCache, { type StylisPlugin } from '@emotion/cache';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs';
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider';
import 'dayjs/locale/ar';
import 'dayjs/locale/en';
import { prefixer } from 'stylis';
import rtlPlugin from 'stylis-plugin-rtl';
import { Suspense, useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { useTranslation } from 'react-i18next';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';

import { FullPageLoader } from '@/components/FullPageLoader';
import { RoyalSkeletonTheme } from '@/components/RoyalSkeletonTheme';
import { createRoyalMarketTheme } from '@/app/theme';
import { MyLocationProvider } from '@/app/providers/MyLocationProvider';
import { useUiStore } from '@/store/uiStore';

export function AppProviders({ children }: PropsWithChildren) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60_000,
            gcTime: 10 * 60_000,
            refetchOnWindowFocus: false,
            retry: 1,
          },
          mutations: { retry: 0 },
        },
      }),
  );

  return (
    <Suspense fallback={<FullPageLoader />}>
      <LanguageDirectionProvider>
        <QueryClientProvider client={queryClient}>
          <MyLocationProvider>{children}</MyLocationProvider>
        </QueryClientProvider>
      </LanguageDirectionProvider>
    </Suspense>
  );
}

function LanguageDirectionProvider({ children }: PropsWithChildren) {
  const { i18n } = useTranslation();
  const mode = useUiStore((state) => state.mode);
  const isRtl = i18n.resolvedLanguage !== 'en';
  const direction = isRtl ? 'rtl' : 'ltr';
  const theme = useMemo(() => createRoyalMarketTheme(direction, mode), [direction, mode]);
  const stylisPlugins = useMemo<StylisPlugin[]>(
    () => (isRtl ? [prefixer, rtlPlugin] : [prefixer]),
    [isRtl],
  );
  const cache = useMemo(
    () =>
      createCache({
        key: isRtl ? 'royalmarket-rtl' : 'royalmarket-ltr',
        stylisPlugins,
      }),
    [isRtl, stylisPlugins],
  );

  useEffect(() => {
    document.documentElement.lang = isRtl ? 'ar' : 'en';
    document.documentElement.dir = direction;
  }, [direction, isRtl]);

  return (
    <CacheProvider value={cache}>
      <ThemeProvider theme={theme}>
        <LocalizationProvider dateAdapter={AdapterDayjs} adapterLocale={isRtl ? 'ar' : 'en'}>
          <CssBaseline />
          <RoyalSkeletonTheme direction={direction} mode={mode}>
            {children}
          </RoyalSkeletonTheme>
          <ToastContainer
            position={isRtl ? 'bottom-right' : 'bottom-left'}
            rtl={isRtl}
            autoClose={4500}
            closeOnClick
          />
        </LocalizationProvider>
      </ThemeProvider>
    </CacheProvider>
  );
}
