import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, describe, expect, it } from 'vitest';

import { OtpInput } from '@/features/auth/OtpInput';

afterEach(cleanup);

function OtpHarness() {
  const [value, setValue] = useState('');
  return (
    <>
      <OtpInput value={value} onChange={setValue} label={(position) => `Digit ${position}`} />
      <output data-testid="value">{value}</output>
    </>
  );
}

describe('OtpInput', () => {
  it('distributes a complete code across the six fields', () => {
    render(<OtpHarness />);

    fireEvent.change(screen.getByLabelText('Digit 1'), { target: { value: '123456' } });

    expect(screen.getByTestId('value')).toHaveTextContent('123456');
    expect(screen.getByLabelText('Digit 6')).toHaveValue('6');
  });

  it('normalizes Arabic-Indic digits', () => {
    render(<OtpHarness />);

    fireEvent.change(screen.getByLabelText('Digit 1'), { target: { value: '١٢٣٤٥٦' } });

    expect(screen.getByTestId('value')).toHaveTextContent('123456');
  });
});
