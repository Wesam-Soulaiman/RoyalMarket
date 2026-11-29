import { createTheme, type Direction } from '@mui/material/styles';

export function createStorefrontTheme(direction: Direction) {
  return createTheme({
    direction,
    palette: {
      mode: 'light',
      primary: { main: '#43B8B4', dark: '#219894', contrastText: '#FFFFFF' },
      secondary: { main: '#FFA85A', dark: '#F18E35', contrastText: '#FFFFFF' },
      error: { main: '#EF6E73' },
      background: { default: '#F7F8FA', paper: '#FFFFFF' },
      text: { primary: '#202326', secondary: '#6F7882' },
      divider: '#E9EDF0',
    },
    typography: {
      fontFamily: 'Tajawal, Inter, system-ui, sans-serif',
      button: { textTransform: 'none', fontWeight: 800 },
    },
    shape: { borderRadius: 18 },
    components: {
      MuiButton: {
        styleOverrides: { root: { minHeight: 46, borderRadius: 14, boxShadow: 'none' } },
      },
      MuiIconButton: {
        styleOverrides: { root: { borderRadius: 14 } },
      },
    },
  });
}
