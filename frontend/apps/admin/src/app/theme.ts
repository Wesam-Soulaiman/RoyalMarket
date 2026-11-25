import { alpha, createTheme, type Direction } from '@mui/material/styles';

export const colors = {
  teal: '#22B3A4',
  tealDark: '#127A70',
  tealSoft: '#D3F0EC',
  ink: '#1F2628',
  inkMuted: '#556064',
  line: '#E1E7E7',
  background: '#F2F5F5',
  white: '#FFFFFF',
  amber: '#E8A33D',
  rose: '#D9645C',
  green: '#4A9E72',
} as const;

export function createRoyalMarketTheme(direction: Direction) {
  return createTheme({
    direction,
    palette: {
      mode: 'light',
      primary: { main: colors.teal, dark: colors.tealDark, light: colors.tealSoft },
      secondary: { main: colors.ink },
      success: { main: colors.green },
      warning: { main: colors.amber },
      error: { main: colors.rose },
      background: { default: colors.background, paper: colors.white },
      text: { primary: colors.ink, secondary: colors.inkMuted },
      divider: colors.line,
    },
    shape: { borderRadius: 11 },
    typography: {
      fontFamily:
        direction === 'rtl'
          ? "'IBM Plex Sans Arabic', 'Segoe UI', Tahoma, sans-serif"
          : "Outfit, 'Segoe UI', Arial, sans-serif",
      h1: { fontSize: '2rem', fontWeight: 700, letterSpacing: '-0.025em' },
      h2: { fontSize: '1.45rem', fontWeight: 700, letterSpacing: '-0.015em' },
      h3: { fontSize: '1.1rem', fontWeight: 650 },
      button: { fontWeight: 650, textTransform: 'none' },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          '*, *::before, *::after': { boxSizing: 'border-box' },
          body: { minWidth: 320, minHeight: '100vh' },
          '#root': { minHeight: '100vh' },
          '::selection': { background: alpha(colors.teal, 0.22) },
        },
      },
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: { root: { borderRadius: 10, minHeight: 42 } },
      },
      MuiCard: {
        styleOverrides: {
          root: {
            border: `1px solid ${colors.line}`,
            boxShadow: '0 1px 2px rgba(31,38,40,.03), 0 6px 20px rgba(31,38,40,.05)',
          },
        },
      },
      MuiTextField: {
        defaultProps: { size: 'small' },
      },
    },
  });
}
