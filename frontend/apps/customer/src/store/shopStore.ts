import type { StorefrontProduct, StorefrontProductVariant } from '@royalmarket/api-client';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export interface CartItem {
  productId: string;
  productSlug: string;
  productNameAr: string;
  productNameEn: string;
  variantId: string;
  variantNameAr: string;
  variantNameEn: string;
  imageUrl: string | null;
  unit: StorefrontProductVariant['unit'];
  unitValue: string;
  saleType: StorefrontProductVariant['sale_type'];
  priceSyp: string | null;
  originalPrice: string;
  originalCurrency: StorefrontProductVariant['sale_currency'];
  quantity: number;
}

interface ShopState {
  cart: CartItem[];
  favoriteProductIds: string[];
  addItem: (product: StorefrontProduct, variant: StorefrontProductVariant) => void;
  incrementItem: (variantId: string) => void;
  decrementItem: (variantId: string) => void;
  removeItem: (variantId: string) => void;
  clearCart: () => void;
  toggleFavorite: (productId: string) => void;
}

function itemFromProduct(product: StorefrontProduct, variant: StorefrontProductVariant): CartItem {
  const primaryImage = product.images.find((image) => image.is_primary) ?? product.images[0];
  return {
    productId: product.id,
    productSlug: product.slug,
    productNameAr: product.name_ar,
    productNameEn: product.name_en,
    variantId: variant.id,
    variantNameAr: variant.name_ar,
    variantNameEn: variant.name_en,
    imageUrl: primaryImage?.thumbnail_url ?? primaryImage?.card_url ?? null,
    unit: variant.unit,
    unitValue: variant.unit_value,
    saleType: variant.sale_type,
    priceSyp: variant.offer_price_syp ?? variant.sale_price_syp,
    originalPrice: variant.offer_price ?? variant.sale_price,
    originalCurrency: variant.sale_currency,
    quantity: 1,
  };
}

export const useShopStore = create<ShopState>()(
  persist(
    (set) => ({
      cart: [],
      favoriteProductIds: [],
      addItem: (product, variant) =>
        set((state) => {
          const existing = state.cart.find((item) => item.variantId === variant.id);
          if (existing) {
            return {
              cart: state.cart.map((item) =>
                item.variantId === variant.id ? { ...item, quantity: item.quantity + 1 } : item,
              ),
            };
          }
          return { cart: [...state.cart, itemFromProduct(product, variant)] };
        }),
      incrementItem: (variantId) =>
        set((state) => ({
          cart: state.cart.map((item) =>
            item.variantId === variantId ? { ...item, quantity: item.quantity + 1 } : item,
          ),
        })),
      decrementItem: (variantId) =>
        set((state) => ({
          cart: state.cart.flatMap((item) => {
            if (item.variantId !== variantId) return [item];
            return item.quantity > 1 ? [{ ...item, quantity: item.quantity - 1 }] : [];
          }),
        })),
      removeItem: (variantId) =>
        set((state) => ({ cart: state.cart.filter((item) => item.variantId !== variantId) })),
      clearCart: () => set({ cart: [] }),
      toggleFavorite: (productId) =>
        set((state) => ({
          favoriteProductIds: state.favoriteProductIds.includes(productId)
            ? state.favoriteProductIds.filter((id) => id !== productId)
            : [...state.favoriteProductIds, productId],
        })),
    }),
    { name: 'royalmarket-customer-shop' },
  ),
);

export function cartItemCount(cart: CartItem[]): number {
  return cart.reduce((total, item) => total + item.quantity, 0);
}
