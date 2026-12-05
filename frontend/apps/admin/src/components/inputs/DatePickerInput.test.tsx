import { LocalizationProvider } from '@mui/x-date-pickers';
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DatePickerInput } from '@/components/inputs/DatePickerInput';
import { DateTimePickerInput } from '@/components/inputs/DateTimePickerInput';

afterEach(cleanup);

function renderWithDateProvider(node: ReactNode) {
  return render(
    <LocalizationProvider dateAdapter={AdapterDayjs} adapterLocale="en">
      {node}
    </LocalizationProvider>,
  );
}

describe('shared date picker inputs', () => {
  it('renders the Darb-style accessible date field with its stored value', () => {
    const { container } = renderWithDateProvider(
      <div id="picker-test-root">
        <DatePickerInput
          name="invoice-date"
          label="Invoice date"
          value="2026-12-05"
          onChange={vi.fn()}
        />
      </div>,
    );

    expect(screen.getByRole('group', { name: 'Invoice date' })).toBeInTheDocument();
    expect(screen.getByRole('spinbutton', { name: 'Month' })).toHaveTextContent('12');
    expect(screen.getByRole('spinbutton', { name: 'Day' })).toHaveTextContent('05');
    expect(screen.getByRole('spinbutton', { name: 'Year' })).toHaveTextContent('2026');

    fireEvent.click(screen.getByLabelText(/Choose date/i));

    expect(container.querySelector('#picker-test-root')).not.toHaveAttribute('aria-hidden');
    expect(screen.getByRole('grid', { name: /December 2026/i })).toBeInTheDocument();
  });

  it('renders a 24-hour date-time field for operational forms', () => {
    renderWithDateProvider(
      <DateTimePickerInput
        name="promotion-starts-at"
        label="Starts at"
        value="2026-12-05T14:30"
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByRole('group', { name: 'Starts at' })).toBeInTheDocument();
    expect(screen.getByRole('spinbutton', { name: 'Hours' })).toHaveTextContent('14');
    expect(screen.getByRole('spinbutton', { name: 'Minutes' })).toHaveTextContent('30');
  });
});
