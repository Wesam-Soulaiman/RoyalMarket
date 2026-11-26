import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ProductColorPickerField } from '@/features/catalog/products/ProductColorPickerField';

vi.mock('react-color', () => ({
  ChromePicker: () => <div data-testid="chrome-picker" />,
}));

afterEach(cleanup);

describe('ProductColorPickerField', () => {
  it('shows the selected color and opens the Darb-style picker', () => {
    render(<ProductColorPickerField label="Color" value="#facc15" onChange={vi.fn()} />);

    const input = screen.getByRole('textbox', { name: 'Color' });
    expect(input).toHaveValue('#FACC15');

    fireEvent.click(input);

    expect(screen.getByTestId('chrome-picker')).toBeInTheDocument();
    expect(screen.getAllByText('#FACC15')).not.toHaveLength(0);
    expect(screen.getByRole('button', { name: 'colorPicker.done' })).toBeInTheDocument();
  });

  it('keeps the color optional and clears a selected value', () => {
    const onChange = vi.fn();
    render(<ProductColorPickerField label="Color" value="#22C55E" onChange={onChange} />);

    fireEvent.click(screen.getByRole('textbox', { name: 'Color' }));
    fireEvent.click(screen.getByRole('button', { name: 'colorPicker.clear' }));

    expect(onChange).toHaveBeenCalledWith('');
  });
});
