import type { ProductImage } from '@royalmarket/api-client';

export const maxProductImageBytes = 10 * 1024 * 1024;

const supportedProductImageTypes = new Set(['image/jpeg', 'image/png', 'image/webp']);

export type ProductImageFileError = 'invalidType' | 'tooLarge';

export function productImageFileError(files: File[]): ProductImageFileError | null {
  if (files.some((file) => !supportedProductImageTypes.has(file.type))) return 'invalidType';
  if (files.some((file) => file.size > maxProductImageBytes)) return 'tooLarge';
  return null;
}

export const productImagesQueryKey = (organizationId: string, productId: string) =>
  ['catalog', 'product-images', organizationId, productId] as const;

export function moveProductImage(
  images: ProductImage[],
  currentIndex: number,
  nextIndex: number,
): ProductImage[] {
  if (
    currentIndex < 0 ||
    nextIndex < 0 ||
    currentIndex >= images.length ||
    nextIndex >= images.length ||
    currentIndex === nextIndex
  ) {
    return images;
  }
  const reordered = [...images];
  const [moved] = reordered.splice(currentIndex, 1);
  if (!moved) return images;
  reordered.splice(nextIndex, 0, moved);
  return reordered;
}
