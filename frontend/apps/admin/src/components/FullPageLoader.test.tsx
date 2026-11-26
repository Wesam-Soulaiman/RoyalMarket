import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { FullPageLoader } from '@/components/FullPageLoader';

describe('FullPageLoader', () => {
  it('renders the shared loading skeleton with an accessible status', () => {
    const { container } = render(<FullPageLoader />);

    expect(screen.getByRole('status', { name: 'Loading' })).toHaveAttribute('aria-busy', 'true');
    expect(container.querySelector('.react-loading-skeleton')).toBeInTheDocument();
  });
});
