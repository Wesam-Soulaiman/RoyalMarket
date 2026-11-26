import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import PaletteRoundedIcon from '@mui/icons-material/PaletteRounded';
import {
  Box,
  Button,
  FormControl,
  IconButton,
  InputAdornment,
  Popover,
  Stack,
  TextField,
  Typography,
  alpha,
} from '@mui/material';
import type { Theme } from '@mui/material/styles';
import { useState, type ReactNode } from 'react';
import { ChromePicker, type ColorResult } from 'react-color';
import { useTranslation } from 'react-i18next';

const DEFAULT_COLOR = '#FACC15';

interface ProductColorPickerFieldProps {
  label: string;
  value?: string | null;
  onChange: (value: string) => void;
  onBlur?: () => void;
  error?: boolean;
  helperText?: ReactNode;
  name?: string;
}

function normalizeHexColor(value?: string | null) {
  const color = value?.trim() ?? '';
  return /^#[0-9a-fA-F]{6}$/.test(color) ? color.toUpperCase() : '';
}

export function ProductColorPickerField({
  label,
  value,
  onChange,
  onBlur,
  error = false,
  helperText,
  name,
}: ProductColorPickerFieldProps) {
  const { t } = useTranslation('products');
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const selectedColor = normalizeHexColor(value);
  const pickerColor = selectedColor || DEFAULT_COLOR;

  const closePicker = () => {
    setAnchorEl(null);
    onBlur?.();
  };

  const changeColor = (result: ColorResult) => {
    onChange(result.hex.toUpperCase());
  };

  return (
    <FormControl fullWidth error={error}>
      <TextField
        fullWidth
        name={name}
        label={label}
        value={selectedColor}
        placeholder={t('colorPicker.empty')}
        error={error}
        helperText={helperText}
        onClick={(event) => setAnchorEl(event.currentTarget)}
        slotProps={{
          htmlInput: {
            readOnly: true,
            style: { cursor: 'pointer', direction: 'ltr' },
          },
          input: {
            startAdornment: (
              <InputAdornment position="start">
                <Box
                  aria-label={t('colorPicker.preview')}
                  sx={{
                    width: 26,
                    height: 26,
                    borderRadius: '50%',
                    bgcolor: selectedColor || 'transparent',
                    backgroundImage: selectedColor
                      ? 'none'
                      : 'linear-gradient(135deg, transparent 44%, currentColor 45%, currentColor 55%, transparent 56%)',
                    color: 'text.disabled',
                    border: '2px solid',
                    borderColor: 'background.paper',
                    boxShadow: (theme: Theme) => `0 0 0 1px ${theme.palette.divider}`,
                  }}
                />
              </InputAdornment>
            ),
            endAdornment: (
              <InputAdornment position="end">
                <IconButton
                  edge="end"
                  aria-label={t('colorPicker.open')}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={(event) => setAnchorEl(event.currentTarget)}
                >
                  <PaletteRoundedIcon />
                </IconButton>
              </InputAdornment>
            ),
          },
        }}
        sx={{ '& .MuiOutlinedInput-root': { cursor: 'pointer' } }}
      />

      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={closePicker}
        disableRestoreFocus
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        slotProps={{
          paper: {
            sx: {
              mt: 1,
              width: 330,
              maxWidth: 'calc(100vw - 32px)',
              overflow: 'hidden',
              borderRadius: 3,
              border: '1px solid',
              borderColor: 'divider',
              bgcolor: 'background.paper',
              boxShadow: 12,
            },
          },
        }}
      >
        <Stack spacing={2} sx={{ p: 2 }}>
          <Stack
            direction="row"
            spacing={1.5}
            sx={{ alignItems: 'center', justifyContent: 'space-between' }}
          >
            <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
              <Box
                sx={{
                  width: 42,
                  height: 42,
                  flexShrink: 0,
                  borderRadius: '50%',
                  bgcolor: pickerColor,
                  border: '2px solid',
                  borderColor: 'background.paper',
                  boxShadow: (theme: Theme) => `0 0 0 1px ${theme.palette.divider}`,
                }}
              />
              <Box>
                <Typography sx={{ fontWeight: 900, lineHeight: 1.2 }}>{label}</Typography>
                <Typography variant="caption" color="text.secondary" dir="ltr">
                  {selectedColor || t('colorPicker.empty')}
                </Typography>
              </Box>
            </Stack>
            <IconButton size="small" aria-label={t('colorPicker.close')} onClick={closePicker}>
              <CloseRoundedIcon fontSize="small" />
            </IconButton>
          </Stack>

          <Box
            sx={{
              borderRadius: 2.5,
              overflow: 'hidden',
              border: '1px solid',
              borderColor: 'divider',
              bgcolor: 'background.paper',
              '& .chrome-picker': {
                width: '100% !important',
                boxShadow: 'none !important',
                borderRadius: '0 !important',
                background: 'transparent !important',
                fontFamily: 'inherit !important',
              },
              '& .chrome-picker input': {
                color: '#111827 !important',
                background: '#FFFFFF !important',
                border: '1px solid #D1D5DB !important',
                boxShadow: 'none !important',
                borderRadius: '8px !important',
                height: '30px !important',
                fontSize: '12px !important',
                fontWeight: '700 !important',
              },
              '& .chrome-picker label': {
                color: '#6B7280 !important',
                fontSize: '11px !important',
                fontWeight: '700 !important',
              },
              '& .chrome-picker svg': { fill: '#111827 !important' },
            }}
          >
            <ChromePicker color={pickerColor} onChange={changeColor} disableAlpha />
          </Box>

          <Box
            sx={{
              p: 1.5,
              borderRadius: 2,
              bgcolor: (theme: Theme) => alpha(theme.palette.primary.main, 0.06),
              border: '1px solid',
              borderColor: 'divider',
            }}
          >
            <Stack direction="row" spacing={1} sx={{ justifyContent: 'space-between' }}>
              <Typography variant="caption" color="text.secondary">
                {t('colorPicker.hex')}
              </Typography>
              <Typography variant="body2" sx={{ fontWeight: 900, fontFamily: 'monospace' }}>
                {selectedColor || t('colorPicker.empty')}
              </Typography>
            </Stack>
          </Box>

          <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
            <Button
              type="button"
              color="inherit"
              variant="outlined"
              disabled={!selectedColor}
              onClick={() => onChange('')}
              sx={{ borderRadius: 2 }}
            >
              {t('colorPicker.clear')}
            </Button>
            <Button
              type="button"
              variant="contained"
              onClick={closePicker}
              sx={{ borderRadius: 2 }}
            >
              {t('colorPicker.done')}
            </Button>
          </Stack>
        </Stack>
      </Popover>
    </FormControl>
  );
}
