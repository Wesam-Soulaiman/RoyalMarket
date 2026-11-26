import { SkeletonTheme } from 'react-loading-skeleton';
import type { PaletteMode } from '@mui/material';
import type { PropsWithChildren } from 'react';

type RoyalSkeletonThemeProps = PropsWithChildren<{
  direction: 'ltr' | 'rtl';
  mode: PaletteMode;
}>;

export function RoyalSkeletonTheme({ children, direction, mode }: RoyalSkeletonThemeProps) {
  const isDark = mode === 'dark';

  return (
    <SkeletonTheme
      baseColor={isDark ? '#252B32' : '#E3E9EF'}
      highlightColor={isDark ? '#39434D' : '#F8FAFC'}
      borderRadius={10}
      duration={1.45}
      direction={direction}
    >
      {children}
    </SkeletonTheme>
  );
}
