import { Box, TextField } from '@mui/material';
import { useMemo, useRef, type ChangeEvent, type ClipboardEvent, type KeyboardEvent } from 'react';

interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  getDigitLabel: (position: number) => string;
  length?: number;
  disabled?: boolean;
  error?: boolean;
  autoFocus?: boolean;
  onComplete?: (value: string) => void;
}

export function OtpInput({
  value,
  onChange,
  getDigitLabel,
  length = 6,
  disabled = false,
  error = false,
  autoFocus = false,
  onComplete,
}: OtpInputProps) {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = useMemo(
    () => Array.from({ length }, (_, index) => value[index] ?? ''),
    [length, value],
  );

  const focusInput = (index: number) => {
    const input = inputRefs.current[index];
    input?.focus();
    input?.select();
  };

  const updateValue = (nextDigits: string[]) => {
    const nextValue = nextDigits.join('').slice(0, length);
    onChange(nextValue);
    if (nextValue.length === length) onComplete?.(nextValue);
  };

  const handleChange = (
    event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
    index: number,
  ) => {
    const numericValue = normalizeDigits(event.target.value).replace(/\D/g, '');
    const nextDigits = [...digits];

    if (!numericValue) {
      nextDigits[index] = '';
      updateValue(nextDigits);
      return;
    }

    for (let offset = 0; offset < numericValue.length; offset += 1) {
      const targetIndex = index + offset;
      if (targetIndex >= length) break;
      nextDigits[targetIndex] = numericValue[offset] ?? '';
    }

    updateValue(nextDigits);
    focusInput(Math.min(index + numericValue.length, length - 1));
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>, index: number) => {
    if (event.key === 'Backspace') {
      event.preventDefault();
      const nextDigits = [...digits];

      if (nextDigits[index]) {
        nextDigits[index] = '';
        updateValue(nextDigits);
      } else if (index > 0) {
        nextDigits[index - 1] = '';
        updateValue(nextDigits);
        focusInput(index - 1);
      }
      return;
    }

    if (event.key === 'ArrowLeft' && index > 0) {
      event.preventDefault();
      focusInput(index - 1);
    } else if (event.key === 'ArrowRight' && index < length - 1) {
      event.preventDefault();
      focusInput(index + 1);
    }
  };

  const handlePaste = (event: ClipboardEvent<HTMLDivElement>) => {
    event.preventDefault();
    const pastedValue = normalizeDigits(event.clipboardData.getData('text'))
      .replace(/\D/g, '')
      .slice(0, length);
    if (!pastedValue) return;

    updateValue(Array.from({ length }, (_, index) => pastedValue[index] ?? ''));
    focusInput(Math.min(pastedValue.length, length - 1));
  };

  return (
    <Box
      dir="ltr"
      onPaste={handlePaste}
      sx={{ display: 'flex', justifyContent: 'center', gap: { xs: 0.5, sm: 1 } }}
    >
      {digits.map((digit, index) => (
        <TextField
          key={index}
          value={digit}
          disabled={disabled}
          error={error}
          autoFocus={autoFocus && index === 0}
          autoComplete={index === 0 ? 'one-time-code' : 'off'}
          inputRef={(element: HTMLInputElement | null) => {
            inputRefs.current[index] = element;
          }}
          onChange={(event) => handleChange(event, index)}
          onKeyDown={(event) => handleKeyDown(event, index)}
          slotProps={{
            htmlInput: {
              inputMode: 'numeric',
              pattern: '[0-9]*',
              maxLength: 1,
              'aria-label': getDigitLabel(index + 1),
            },
          }}
          sx={{
            width: 'clamp(36px, 11vw, 50px)',
            '& .MuiInputBase-input': {
              height: { xs: 48, sm: 54 },
              p: 0,
              textAlign: 'center',
              fontSize: { xs: '1.15rem', sm: '1.35rem' },
              fontWeight: 800,
            },
            '& .MuiOutlinedInput-root': { borderRadius: 3 },
          }}
        />
      ))}
    </Box>
  );
}

function normalizeDigits(value: string): string {
  return value
    .replace(/[٠-٩]/g, (digit) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(digit)))
    .replace(/[۰-۹]/g, (digit) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(digit)));
}
