import createCache, { type StylisPlugin } from '@emotion/cache';
import { CacheProvider } from '@emotion/react';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect, useMemo, useState, type PropsWithChildren } from 'react';
import { useTranslation } from 'react-i18next';
import { SkeletonTheme } from 'react-loading-skeleton';
import { prefixer } from 'stylis';
import rtlPlugin from 'stylis-plugin-rtl';

import { createStorefrontTheme } from '@/app/theme';
import { PushNotificationsProvider } from '@/features/notifications/PushNotificationsProvider';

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
        },
      }),
  );

  return (
    <LanguageDirectionProvider>
      <QueryClientProvider client={queryClient}>
        <PushNotificationsProvider>{children}</PushNotificationsProvider>
      </QueryClientProvider>
    </LanguageDirectionProvider>
  );
}

function LanguageDirectionProvider({ children }: PropsWithChildren) {
  const { i18n } = useTranslation();
  const isRtl = i18n.resolvedLanguage !== 'en';
  const direction = isRtl ? 'rtl' : 'ltr';
  const theme = useMemo(() => createStorefrontTheme(direction), [direction]);
  const stylisPlugins = useMemo<StylisPlugin[]>(
    () => (isRtl ? [prefixer, rtlPlugin] : [prefixer]),
    [isRtl],
  );
  const cache = useMemo(
    () =>
      createCache({
        key: isRtl ? 'storefront-rtl' : 'storefront-ltr',
        stylisPlugins,
      }),
    [isRtl, stylisPlugins],
  );

  useEffect(() => {
    document.documentElement.lang = isRtl ? 'ar' : 'en';
    document.documentElement.dir = direction;
    localStorage.setItem('royalmarket-customer-language', isRtl ? 'ar' : 'en');
  }, [direction, isRtl]);

  return (
    <CacheProvider value={cache}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <SkeletonTheme
          baseColor="#E9EDF0"
          highlightColor="#F8FAFB"
          direction={isRtl ? 'rtl' : 'ltr'}
        >
          {children}
        </SkeletonTheme>
      </ThemeProvider>
    </CacheProvider>
  );
}
