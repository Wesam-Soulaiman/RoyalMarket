export const storefrontSlug = import.meta.env.VITE_STOREFRONT_SLUG ?? 'royal-market';

export const firebaseConfig = Object.freeze({
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY ?? '',
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN ?? '',
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID ?? '',
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET ?? '',
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID ?? '',
  appId: import.meta.env.VITE_FIREBASE_APP_ID ?? '',
});

export const firebaseVapidKey = import.meta.env.VITE_FIREBASE_VAPID_KEY ?? '';

export const isFirebasePushConfigured = Boolean(
  firebaseConfig.apiKey &&
  firebaseConfig.projectId &&
  firebaseConfig.messagingSenderId &&
  firebaseConfig.appId &&
  firebaseVapidKey,
);

const defaultLatitude = Number(import.meta.env.VITE_STOREFRONT_DEFAULT_LAT ?? '34.802075');
const defaultLongitude = Number(import.meta.env.VITE_STOREFRONT_DEFAULT_LNG ?? '38.996815');

export const storefrontDefaultLocation: [number, number] = [
  Number.isFinite(defaultLatitude) ? defaultLatitude : 34.802075,
  Number.isFinite(defaultLongitude) ? defaultLongitude : 38.996815,
];

export const mapTileProvider = Object.freeze({
  url: import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  attribution:
    import.meta.env.VITE_MAP_TILE_ATTRIBUTION ||
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  maxZoom: 19,
});

export const storefrontQueryKeys = {
  meta: [storefrontSlug, 'storefront', 'meta'] as const,
  banners: [storefrontSlug, 'storefront', 'banners'] as const,
  categories: [storefrontSlug, 'storefront', 'categories'] as const,
  products: (filters: object) => [storefrontSlug, 'storefront', 'products', filters] as const,
  product: (slug: string) => [storefrontSlug, 'storefront', 'product', slug] as const,
  deliveryZones: [storefrontSlug, 'storefront', 'delivery-zones'] as const,
  customerAddress: [storefrontSlug, 'customer', 'address'] as const,
  customerOrders: (page: number) => [storefrontSlug, 'customer', 'orders', page] as const,
  customerOrder: (orderId: string) =>
    [storefrontSlug, 'customer', 'orders', 'detail', orderId] as const,
};
