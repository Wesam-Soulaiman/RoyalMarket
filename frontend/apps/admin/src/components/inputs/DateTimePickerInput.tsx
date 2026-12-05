import { DesktopDateTimePicker, type DesktopDateTimePickerProps } from '@mui/x-date-pickers';
import dayjs from 'dayjs';
import { useState, type ReactNode } from 'react';

type DateTimePickerInputProps = Omit<
  DesktopDateTimePickerProps,
  'value' | 'onChange' | 'slotProps' | 'minDateTime' | 'maxDateTime'
> & {
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: boolean;
  helperText?: ReactNode;
  required?: boolean;
  onBlur?: () => void;
  minDateTime?: string;
  maxDateTime?: string;
};

/** Date-and-time counterpart of the shared Darb-style picker. */
export function DateTimePickerInput(props: DateTimePickerInputProps) {
  return <DateTimePickerControl key={props.value} {...props} />;
}

function DateTimePickerControl({
  name,
  label,
  value,
  onChange,
  error = false,
  helperText,
  required = false,
  onBlur,
  minDateTime,
  maxDateTime,
  ...props
}: DateTimePickerInputProps) {
  const [pickerValue, setPickerValue] = useState(() => toPickerValue(value));
  const parsedMinDateTime = toPickerValue(minDateTime);
  const parsedMaxDateTime = toPickerValue(maxDateTime);

  return (
    <DesktopDateTimePicker
      ampm={false}
      label={label}
      value={pickerValue}
      {...(parsedMinDateTime ? { minDateTime: parsedMinDateTime } : {})}
      {...(parsedMaxDateTime ? { maxDateTime: parsedMaxDateTime } : {})}
      onChange={(newValue) => {
        setPickerValue(newValue);
        if (newValue === null) onChange('');
        else if (newValue.isValid()) onChange(newValue.format('YYYY-MM-DDTHH:mm'));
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
