import { catalogApi, type Product, type ProductImage } from '@royalmarket/api-client';

type UploadProductImage = typeof catalogApi.uploadProductImage;

export interface PendingImageUploadResult {
  product: Product;
  failedFiles: File[];
  uploadedCount: number;
}

export async function uploadPendingProductImages(
  organizationId: string,
  product: Product,
  files: File[],
  uploadProductImage: UploadProductImage = catalogApi.uploadProductImage,
): Promise<PendingImageUploadResult> {
  const uploadedImages: ProductImage[] = [];
  const failedFiles: File[] = [];

  for (const file of files) {
    try {
      uploadedImages.push(
        await uploadProductImage(
          organizationId,
          product.id,
          file,
          product.name_ar,
          product.name_en,
        ),
      );
    } catch {
      failedFiles.push(file);
    }
  }

  const imagesById = new Map(
    [...product.images, ...uploadedImages].map((image) => [image.id, image] as const),
  );

  return {
    product: { ...product, images: [...imagesById.values()] },
    failedFiles,
    uploadedCount: uploadedImages.length,
  };
}
