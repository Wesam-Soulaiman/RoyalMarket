import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { PendingProductImagesEditor } from '@/features/catalog/products/PendingProductImagesEditor';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));

vi.mock('react-toastify', () => ({
  toast: { error: vi.fn() },
}));

beforeEach(() => {
  Object.defineProperty(URL, 'createObjectURL', {
    configurable: true,
    value: vi.fn(() => 'blob:product-preview'),
  });
  Object.defineProperty(URL, 'revokeObjectURL', {
    configurable: true,
    value: vi.fn(),
  });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('PendingProductImagesEditor', () => {
  it('keeps a dropped image in the creation form and renders its preview', async () => {
    function Example() {
      const [files, setFiles] = useState<File[]>([]);
      return <PendingProductImagesEditor files={files} onChange={setFiles} />;
    }

    render(<Example />);
    const file = new File(['image-content'], 'front.webp', { type: 'image/webp' });

    fireEvent.drop(screen.getByRole('button', { name: 'images.dropzoneAria' }), {
      dataTransfer: {
        files: [file],
        items: [{ getAsFile: () => file, kind: 'file', type: file.type }],
        types: ['Files'],
      },
    });

    expect(await screen.findByRole('img', { name: 'front.webp' })).toHaveAttribute(
      'src',
      'blob:product-preview',
    );
    expect(screen.getByText('images.primary')).toBeInTheDocument();
  });
});
