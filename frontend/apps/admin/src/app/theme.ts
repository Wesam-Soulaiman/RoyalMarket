import { alpha, createTheme, type Direction, type PaletteMode } from '@mui/material/styles';
import type {} from '@mui/x-date-pickers/themeAugmentation';

export const colors = {
  teal: '#22B3A4',
  tealDark: '#127A70',
  tealSoft: '#D3F0EC',
  ink: '#0F172A',
  inkMuted: '#475569',
  line: 'rgba(15,23,42,.08)',
  background: '#F5F7FB',
  white: '#FFFFFF',
  amber: '#E8A33D',
  rose: '#D9645C',
  green: '#4A9E72',
} as const;

export function createRoyalMarketTheme(direction: Direction, mode: PaletteMode) {
  const isDark = mode === 'dark';
  const cardBorder = isDark ? 'rgba(255,255,255,.08)' : 'rgba(15,23,42,.08)';
  const surface = isDark ? '#171B21' : colors.white;
  const shadow = isDark ? '0 18px 45px rgba(0,0,0,.35)' : '0 16px 40px rgba(15,23,42,.08)';

  return createTheme({
    direction,
    palette: {
      mode,
      primary: {
        main: colors.teal,
        dark: colors.tealDark,
        light: isDark ? '#52CBBF' : colors.tealSoft,
        contrastText: '#FFFFFF',
      },
      secondary: { main: '#9D9D6E' },
      success: { main: colors.green },
      warning: { main: colors.amber },
      error: { main: colors.rose },
      info: { main: '#3E7CC4' },
      background: { default: isDark ? '#0F1216' : colors.background, paper: surface },
      text: {
        primary: isDark ? '#F8FAFC' : colors.ink,
        secondary: isDark ? '#CBD5E1' : colors.inkMuted,
        disabled: isDark ? '#64748B' : '#94A3B8',
      },
      divider: isDark ? 'rgba(255,255,255,.10)' : colors.line,
    },
    shape: { borderRadius: 14 },
    typography: {
      fontFamily:
        direction === 'rtl'
          ? "'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif"
          : "Outfit, 'Segoe UI', Arial, sans-serif",
      h1: { fontSize: '2.5rem', lineHeight: 1.2, fontWeight: 700 },
      h2: { fontSize: '2rem', lineHeight: 1.25, fontWeight: 700 },
      h3: { fontSize: '1.625rem', lineHeight: 1.3, fontWeight: 700 },
      h4: { fontSize: '1.375rem', lineHeight: 1.35, fontWeight: 700 },
      h5: { fontSize: '1.125rem', lineHeight: 1.45, fontWeight: 650 },
      h6: { fontSize: '1rem', lineHeight: 1.5, fontWeight: 650 },
      body1: { fontSize: '1rem', lineHeight: 1.7 },
      body2: { fontSize: '.875rem', lineHeight: 1.7 },
      subtitle1: { fontSize: '1rem', lineHeight: 1.55, fontWeight: 650 },
      subtitle2: { fontSize: '.875rem', lineHeight: 1.6, fontWeight: 650 },
      caption: { fontSize: '.75rem', lineHeight: 1.6 },
      overline: { fontSize: '.75rem', lineHeight: 1.6, fontWeight: 700, letterSpacing: '.08em' },
      button: { fontWeight: 700, textTransform: 'none' },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          '*, *::before, *::after': { boxSizing: 'border-box' },
          html: { width: '100%', minHeight: '100%', WebkitFontSmoothing: 'antialiased' },
          body: {
            minWidth: 320,
            minHeight: '100vh',
            margin: 0,
            backgroundColor: isDark ? '#0F1216' : colors.background,
          },
          '#root': { minHeight: '100vh' },
          a: { color: 'inherit', textDecoration: 'none' },
          '::selection': { background: alpha(colors.teal, 0.22) },
          '::-webkit-scrollbar': { width: 8, height: 8 },
          '::-webkit-scrollbar-track': { backgroundColor: 'transparent' },
          '::-webkit-scrollbar-thumb': {
            borderRadius: 999,
            backgroundColor: isDark ? 'rgba(255,255,255,.18)' : 'rgba(15,23,42,.20)',
          },
          '.leaflet-container': {
            zIndex: 0,
            fontFamily:
              direction === 'rtl'
                ? "'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif"
                : "Outfit, 'Segoe UI', Arial, sans-serif",
            backgroundColor: isDark ? '#171B21' : '#E7ECEF',
          },
          '.leaflet-container .leaflet-popup-content-wrapper': {
            backgroundColor: surface,
            color: isDark ? '#F8FAFC' : colors.ink,
            textAlign: 'start',
            borderRadius: 12,
            border: `1px solid ${cardBorder}`,
            boxShadow: shadow,
          },
          '.leaflet-container .leaflet-popup-content': {
            marginBlock: 12,
            marginInlineStart: 14,
            marginInlineEnd: 34,
            width: 'auto !important',
            minWidth: 220,
            maxWidth: 340,
            lineHeight: 'inherit',
          },
          '.leaflet-container .leaflet-popup-tip': {
            backgroundColor: surface,
            border: `1px solid ${cardBorder}`,
            boxShadow: 'none',
          },
          '.leaflet-container .leaflet-popup a.leaflet-popup-close-button': {
            color: isDark ? '#CBD5E1' : colors.inkMuted,
            insetInlineEnd: 4,
            insetInlineStart: 'auto !important',
            top: 6,
          },
          '.leaflet-container .leaflet-bar a': {
            backgroundColor: surface,
            color: isDark ? '#F8FAFC' : colors.ink,
            borderBottomColor: isDark ? 'rgba(255,255,255,.10)' : colors.line,
          },
          '.leaflet-container .leaflet-bar a:hover': {
            backgroundColor: isDark ? 'rgba(255,255,255,.08)' : '#F1F5F9',
            color: isDark ? '#F8FAFC' : colors.ink,
          },
          '.leaflet-container .leaflet-control-attribution': {
            backgroundColor: alpha(surface, 0.88),
            color: isDark ? '#CBD5E1' : colors.inkMuted,
          },
          '.leaflet-container .leaflet-control-attribution a': {
            color: colors.tealDark,
          },
        },
      },
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: {
            borderRadius: 12,
            minHeight: 42,
            paddingInline: 18,
            transition: 'background-color 180ms ease, box-shadow 180ms ease, transform 180ms ease',
            '&:hover': { transform: 'translateY(-1px)' },
          },
        },
      },
      MuiIconButton: {
        styleOverrides: {
          root: { borderRadius: 12 },
        },
      },
      MuiPaper: {
        styleOverrides: {
          root: {
            position: 'relative',
            backgroundImage: 'none',
          },
        },
      },
      MuiCard: {
        styleOverrides: {
          root: {
            borderRadius: 18,
            backgroundImage: 'none',
            backgroundColor: surface,
            border: `1px solid ${cardBorder}`,
            boxShadow: shadow,
          },
        },
      },
      MuiCardContent: {
        styleOverrides: {
          root: {
            padding: 20,
            '&:last-child': { paddingBottom: 20 },
          },
        },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12,
            backgroundColor: isDark ? 'rgba(255,255,255,.03)' : 'rgba(255,255,255,.9)',
          },
        },
      },
      MuiTextField: {
        defaultProps: { size: 'small', fullWidth: true },
      },
      MuiPickersTextField: {
        defaultProps: { size: 'small', fullWidth: true },
      },
      MuiPickersOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12,
            backgroundColor: isDark ? 'rgba(255,255,255,.03)' : 'rgba(255,255,255,.9)',
          },
          sectionsContainer: {
            paddingBlock: 12,
          },
        },
      },
      MuiMenu: {
        defaultProps: { slotProps: { paper: { elevation: 8 } } },
      },
      MuiTooltip: {
        defaultProps: { arrow: true, enterDelay: 450 },
      },
    },
  });
}
