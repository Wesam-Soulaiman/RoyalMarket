import { TextField } from '@mui/material';
import { useMemo, useRef, type ChangeEvent, type ClipboardEvent, type KeyboardEvent } from 'react';

interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  label: (position: number) => string;
  disabled?: boolean;
  error?: boolean;
}

const OTP_LENGTH = 6;

export function OtpInput({
  value,
  onChange,
  label,
  disabled = false,
  error = false,
}: OtpInputProps) {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = useMemo(
    () => Array.from({ length: OTP_LENGTH }, (_, index) => value[index] ?? ''),
    [value],
  );

  const focusInput = (index: number) => {
    const input = inputRefs.current[index];
    input?.focus();
    input?.select();
  };

  const updateValue = (nextDigits: string[]) => {
    onChange(nextDigits.join('').slice(0, OTP_LENGTH));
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
      if (targetIndex >= OTP_LENGTH) break;
      nextDigits[targetIndex] = numericValue[offset] ?? '';
    }
    updateValue(nextDigits);
    focusInput(Math.min(index + numericValue.length, OTP_LENGTH - 1));
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>, index: number) => {
    if (event.key === 'Backspace') {
      event.preventDefault();
      const nextDigits = [...digits];
      if (nextDigits[index]) {
        nextDigits[index] = '';
      } else if (index > 0) {
        nextDigits[index - 1] = '';
        focusInput(index - 1);
      }
      updateValue(nextDigits);
      return;
    }
    if (event.key === 'ArrowLeft' && index > 0) focusInput(index - 1);
    if (event.key === 'ArrowRight' && index < OTP_LENGTH - 1) focusInput(index + 1);
  };

  const handlePaste = (event: ClipboardEvent<HTMLDivElement>) => {
    event.preventDefault();
    const pasted = normalizeDigits(event.clipboardData.getData('text'))
      .replace(/\D/g, '')
      .slice(0, OTP_LENGTH);
    if (!pasted) return;
    updateValue(Array.from({ length: OTP_LENGTH }, (_, index) => pasted[index] ?? ''));
    focusInput(Math.min(pasted.length, OTP_LENGTH - 1));
  };

  return (
    <div className="otp-input" dir="ltr" onPaste={handlePaste}>
      {digits.map((digit, index) => (
        <TextField
          key={index}
          value={digit}
          disabled={disabled}
          error={error}
          autoFocus={index === 0}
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
              'aria-label': label(index + 1),
            },
          }}
        />
      ))}
    </div>
  );
}

function normalizeDigits(value: string): string {
  return value
    .replace(/[٠-٩]/g, (digit) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(digit)))
    .replace(/[۰-۹]/g, (digit) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(digit)));
}
