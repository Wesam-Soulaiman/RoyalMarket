import {
  Autocomplete,
  createFilterOptions,
  TextField,
  type SxProps,
  type Theme,
} from '@mui/material';
import { useTheme } from '@mui/material/styles';
import type { ReactNode, Ref } from 'react';

export interface SearchSelectOption<T extends string | number = string> {
  value: T;
  label: string;
  keywords?: readonly string[];
  disabled?: boolean;
}

interface SearchSelectBaseProps<T extends string | number> {
  options: readonly SearchSelectOption<T>[];
  label: string;
  name?: string;
  placeholder?: string;
  noOptionsText?: string;
  helperText?: ReactNode;
  error?: boolean;
  required?: boolean;
  disabled?: boolean;
  readOnly?: boolean;
  autoFocus?: boolean;
  size?: 'small' | 'medium';
  loading?: boolean;
  loadingText?: string;
  onBlur?: () => void;
  inputRef?: Ref<HTMLInputElement>;
  sx?: SxProps<Theme>;
}

export interface SearchSelectProps<T extends string | number> extends SearchSelectBaseProps<T> {
  value: T | null;
  onChange: (value: T | null) => void;
  disableClearable?: boolean;
}

export function SearchSelect<T extends string | number>({
  options,
  value,
  onChange,
  disableClearable = true,
  label,
  name,
  placeholder,
  noOptionsText,
  helperText,
  error = false,
  required = false,
  disabled = false,
  readOnly = false,
  autoFocus = false,
  size,
  loading = false,
  loadingText,
  onBlur,
  inputRef,
  sx,
}: SearchSelectProps<T>) {
  const selectedOption = options.find((option) => Object.is(option.value, value)) ?? null;
  const text = getInterfaceText();
  const effectiveSize = useSearchFieldSize(size);

  return (
    <Autocomplete
      fullWidth
      size={effectiveSize}
      options={options}
      value={selectedOption}
      disableClearable={disableClearable}
      disabled={disabled}
      readOnly={readOnly}
      loading={loading}
      noOptionsText={noOptionsText ?? text.noOptions}
      loadingText={loadingText ?? text.loading}
      openText={text.open}
      closeText={text.close}
      clearText={text.clear}
      getOptionLabel={(option) => option.label}
      getOptionDisabled={(option) => Boolean(option.disabled)}
      isOptionEqualToValue={(option, selected) => Object.is(option.value, selected.value)}
      filterOptions={createSearchFilter<T>()}
      onChange={(_event, option) => onChange(option?.value ?? null)}
      onBlur={onBlur}
      sx={sx}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          name={name}
          placeholder={placeholder}
          helperText={helperText}
          error={error}
          required={required}
          autoFocus={autoFocus}
          size={effectiveSize}
          inputRef={inputRef}
          sx={searchFieldSx(effectiveSize, false)}
        />
      )}
    />
  );
}

export interface SearchMultiSelectProps<
  T extends string | number,
> extends SearchSelectBaseProps<T> {
  value: readonly T[];
  onChange: (value: T[]) => void;
  limitTags?: number;
}

export function SearchMultiSelect<T extends string | number>({
  options,
  value,
  onChange,
  limitTags = 2,
  label,
  name,
  placeholder,
  noOptionsText,
  helperText,
  error = false,
  required = false,
  disabled = false,
  readOnly = false,
  autoFocus = false,
  size,
  loading = false,
  loadingText,
  onBlur,
  inputRef,
  sx,
}: SearchMultiSelectProps<T>) {
  const selectedOptions = options.filter((option) =>
    value.some((selectedValue) => Object.is(option.value, selectedValue)),
  );
  const text = getInterfaceText();
  const effectiveSize = useSearchFieldSize(size);

  return (
    <Autocomplete
      multiple
      fullWidth
      size={effectiveSize}
      disableCloseOnSelect
      options={options}
      value={selectedOptions}
      limitTags={limitTags}
      disabled={disabled}
      readOnly={readOnly}
      loading={loading}
      noOptionsText={noOptionsText ?? text.noOptions}
      loadingText={loadingText ?? text.loading}
      openText={text.open}
      closeText={text.close}
      clearText={text.clear}
      getOptionLabel={(option) => option.label}
      getOptionDisabled={(option) => Boolean(option.disabled)}
      isOptionEqualToValue={(option, selected) => Object.is(option.value, selected.value)}
      filterOptions={createSearchFilter<T>()}
      onChange={(_event, selected) => onChange(selected.map((option) => option.value))}
      onBlur={onBlur}
      sx={sx}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          name={name}
          placeholder={placeholder}
          helperText={helperText}
          error={error}
          required={required}
          autoFocus={autoFocus}
          size={effectiveSize}
          inputRef={inputRef}
          sx={searchFieldSx(effectiveSize, true)}
        />
      )}
    />
  );
}

function createSearchFilter<T extends string | number>() {
  return createFilterOptions<SearchSelectOption<T>>({
    stringify: (option) => [option.label, ...(option.keywords ?? [])].join(' '),
    trim: true,
  });
}

function useSearchFieldSize(size?: 'small' | 'medium'): 'small' | 'medium' {
  const theme = useTheme();
  return size ?? theme.components?.MuiTextField?.defaultProps?.size ?? 'medium';
}

function searchFieldSx(size: 'small' | 'medium', multiple: boolean): SxProps<Theme> {
  const height = size === 'small' ? 40 : 56;

  return {
    '& .MuiInputBase-root': {
      height,
      minHeight: height,
      ...(multiple
        ? {
            flexWrap: 'nowrap',
            overflow: 'hidden',
          }
        : {}),
    },
    ...(multiple
      ? {
          '& .MuiAutocomplete-tag': {
            flexShrink: 1,
            maxWidth: '40%',
          },
        }
      : {}),
  };
}

function getInterfaceText() {
  const isArabic =
    typeof document !== 'undefined' &&
    (document.documentElement.lang.startsWith('ar') || document.documentElement.dir === 'rtl');

  return isArabic
    ? {
        noOptions: 'لا توجد خيارات',
        loading: 'جارٍ التحميل…',
        open: 'فتح',
        close: 'إغلاق',
        clear: 'مسح',
      }
    : {
        noOptions: 'No options',
        loading: 'Loading…',
        open: 'Open',
        close: 'Close',
        clear: 'Clear',
      };
}
