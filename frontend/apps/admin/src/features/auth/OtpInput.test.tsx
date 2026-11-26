import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OtpInput } from '@/features/auth/OtpInput';

afterEach(cleanup);

describe('OtpInput', () => {
  it('distributes a pasted code and normalizes Arabic and Persian digits', () => {
    const onChange = vi.fn();
    const onComplete = vi.fn();

    render(
      <OtpInput
        value=""
        onChange={onChange}
        onComplete={onComplete}
        getDigitLabel={(position) => `Digit ${position}`}
      />,
    );

    fireEvent.paste(screen.getByLabelText('Digit 1'), {
      clipboardData: { getData: () => '١2-۳4 ٥6' },
    });

    expect(onChange).toHaveBeenLastCalledWith('123456');
    expect(onComplete).toHaveBeenCalledWith('123456');
  });

  it('clears the current digit with Backspace', () => {
    const onChange = vi.fn();

    render(
      <OtpInput value="12" onChange={onChange} getDigitLabel={(position) => `Digit ${position}`} />,
    );

    fireEvent.keyDown(screen.getByLabelText('Digit 2'), { key: 'Backspace' });

    expect(onChange).toHaveBeenLastCalledWith('1');
  });
});
