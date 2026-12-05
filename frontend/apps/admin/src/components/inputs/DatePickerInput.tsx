import { DesktopDatePicker, type DesktopDatePickerProps } from '@mui/x-date-pickers';
import dayjs from 'dayjs';
import { useState, type ReactNode } from 'react';

type DatePickerInputProps = Omit<
  DesktopDatePickerProps,
  'value' | 'onChange' | 'slotProps' | 'minDate' | 'maxDate'
> & {
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: boolean;
  helperText?: ReactNode;
  required?: boolean;
  onBlur?: () => void;
  minDate?: string;
  maxDate?: string;
};

/** The shared RoyalMarket date field, matching the Darb dashboard picker. */
export function DatePickerInput(props: DatePickerInputProps) {
  return <DatePickerControl key={props.value} {...props} />;
}

function DatePickerControl({
  name,
  label,
  value,
  onChange,
  error = false,
  helperText,
  required = false,
  onBlur,
  minDate,
  maxDate,
  ...props
}: DatePickerInputProps) {
  const [pickerValue, setPickerValue] = useState(() => toPickerValue(value));
  const parsedMinDate = toPickerValue(minDate);
  const parsedMaxDate = toPickerValue(maxDate);

  return (
    <DesktopDatePicker
      label={label}
      value={pickerValue}
      {...(parsedMinDate ? { minDate: parsedMinDate } : {})}
      {...(parsedMaxDate ? { maxDate: parsedMaxDate } : {})}
      onChange={(newValue) => {
        setPickerValue(newValue);
        if (newValue === null) onChange('');
        else if (newValue.isValid()) onChange(newValue.format('YYYY-MM-DD'));
      }}
      {...(onBlur ? { onClose: onBlur } : {})}
      slotProps={{
        textField: {
          name,
          error,
          helperText,
          required,
          ...(onBlur ? { onBlur } : {}),
        },
      }}
      {...props}
    />
  );
}

function toPickerValue(value?: string) {
  if (!value) return null;
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed : null;
}
