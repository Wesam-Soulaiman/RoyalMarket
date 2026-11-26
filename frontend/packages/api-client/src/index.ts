import axios, { type AxiosError, type AxiosRequestConfig } from 'axios';

export interface OrganizationSummary {
  id: string;
  slug: string;
  name_ar: string;
  name_en: string;
}

export interface EmployeeMembership {
  employee_id: string;
  employee_code: string;
  organization: OrganizationSummary;
  branch_id: string | null;
  permission_codes: string[];
}

export interface UserSession {
  id: string;
  phone_number: string;
  full_name: string;
  preferred_language: 'ar' | 'en';
  is_phone_verified: boolean;
  employee_memberships: EmployeeMembership[];
}

export interface OtpChallenge {
  challenge_id: string;
  expires_in: number;
  resend_after: number;
}

export interface Category {
  id: string;
  parent: string | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CategoryTreeNode {
  id: string;
  parent_id: string | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  sort_order: number;
  is_active: boolean;
  children: CategoryTreeNode[];
}

export interface CategoryWritePayload {
  parent_id?: string | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar?: string;
  description_en?: string;
  sort_order?: number;
}

export type CategoryUpdatePayload = Partial<CategoryWritePayload>;

export interface Brand {
  id: string;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BrandWritePayload {
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar?: string;
  description_en?: string;
  sort_order?: number;
}

export type BrandUpdatePayload = Partial<BrandWritePayload>;

export interface BrandListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export type ProductUnit = 'piece' | 'box' | 'kilogram' | 'gram' | 'liter';
export type ProductSaleType = 'unit' | 'weight';
export type ProductCurrency = 'USD' | 'SYP';
export type ProductImageStatus = 'pending' | 'processing' | 'ready' | 'failed';

export interface CatalogSummary {
  id: string;
  name_ar: string;
  name_en: string;
  slug: string;
  is_active: boolean;
}

export interface ProductVariant {
  id: string;
  name_ar: string;
  name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sale_price: string;
  sale_currency: ProductCurrency;
  offer_price: string | null;
  purchase_cost_usd: string;
  sort_order: number;
  is_default: boolean;
  is_active: boolean;
  option_selections: VariantOptionSelection[];
  created_at: string;
  updated_at: string;
}

export interface ProductOptionValue {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  color_hex: string;
  sort_order: number;
  is_active: boolean;
}

export interface ProductOption {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  is_required: boolean;
  sort_order: number;
  is_active: boolean;
  values: ProductOptionValue[];
}

export interface VariantOptionSelection {
  option_id: string;
  option_code: string;
  option_name_ar: string;
  option_name_en: string;
  value_id: string;
  value_code: string;
  value_name_ar: string;
  value_name_en: string;
  color_hex: string;
}

export interface ProductImage {
  id: string;
  alt_text_ar: string;
  alt_text_en: string;
  mime_type: string;
  file_size: number;
  original_width: number;
  original_height: number;
  thumbnail_url: string | null;
  thumbnail_width: number;
  thumbnail_height: number;
  card_url: string | null;
  card_width: number;
  card_height: number;
  detail_url: string | null;
  detail_width: number;
  detail_height: number;
  sort_order: number;
  is_primary: boolean;
  status: ProductImageStatus;
  processing_error: string;
  created_at: string;
  updated_at: string;
}

export interface Product {
  id: string;
  category: CatalogSummary;
  brand: CatalogSummary | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  sort_order: number;
  is_active: boolean;
  options: ProductOption[];
  variants: ProductVariant[];
  images: ProductImage[];
  created_at: string;
  updated_at: string;
}

export interface ProductOptionValueWritePayload {
  id?: string;
  code: string;
  name_ar: string;
  name_en: string;
  color_hex?: string;
  sort_order?: number;
  is_active?: boolean;
}

export interface ProductOptionWritePayload {
  id?: string;
  code: string;
  name_ar: string;
  name_en: string;
  is_required?: boolean;
  sort_order?: number;
  is_active?: boolean;
  values: ProductOptionValueWritePayload[];
}

export interface ProductOptionSelectionWritePayload {
  option_code: string;
  value_code: string;
}

export interface ProductVariantWritePayload {
  id?: string;
  name_ar: string;
  name_en: string;
  sku?: string;
  barcode?: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sale_price: string;
  sale_currency: ProductCurrency;
  offer_price?: string | null;
  purchase_cost_usd: string;
  sort_order?: number;
  is_default?: boolean;
  is_active?: boolean;
  option_selections?: ProductOptionSelectionWritePayload[];
}

export interface ProductWritePayload {
  category_id: string;
  brand_id?: string | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar?: string;
  description_en?: string;
  sort_order?: number;
  options?: ProductOptionWritePayload[];
  variants: ProductVariantWritePayload[];
}

export type ProductUpdatePayload = Partial<Omit<ProductWritePayload, 'variants'>> & {
  variants?: ProductVariantWritePayload[];
};

export interface ProductListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
  category_id?: string;
  brand_id?: string;
}

export interface ProductImageUpdatePayload {
  alt_text_ar?: string;
  alt_text_en?: string;
  sort_order?: number;
  is_primary?: boolean;
}

export type InventoryStockStatus = 'all' | 'in_stock' | 'low_stock' | 'out_of_stock';
export type InventoryExpiryFilter = 'all' | 'expired' | '7' | '15' | '30' | 'none';

export interface InventoryBalance {
  id: string;
  warehouse: string;
  warehouse_name_ar: string;
  warehouse_name_en: string;
  warehouse_code: string;
  variant: string;
  product_id: string;
  product_name_ar: string;
  product_name_en: string;
  category_id: string;
  category_name_ar: string;
  category_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  on_hand: string;
  reserved: string;
  available: string;
  low_stock_threshold: string;
  nearest_expiry_date: string | null;
  days_until_expiry: number | null;
  is_low_stock: boolean;
  is_out_of_stock: boolean;
  created_at: string;
  updated_at: string;
}

export interface InventorySummary {
  total: number;
  in_stock: number;
  low_stock: number;
  out_of_stock: number;
  expired: number;
  expiring_soon: number;
}

export interface InventoryListParams {
  page?: number;
  page_size?: number;
  search?: string;
  warehouse_id?: string;
  category_id?: string;
  stock_status?: InventoryStockStatus;
  expiry?: InventoryExpiryFilter;
}

export type StockMovementType =
  | 'opening'
  | 'purchase_receipt'
  | 'reservation'
  | 'reservation_release'
  | 'online_sale'
  | 'pos_sale'
  | 'return_good'
  | 'return_damaged'
  | 'expiry'
  | 'loss'
  | 'count_adjustment'
  | 'admin_adjustment';

export interface StockMovement {
  id: string;
  balance: string;
  warehouse: string;
  warehouse_name_ar: string;
  warehouse_name_en: string;
  variant: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  movement_type: StockMovementType;
  on_hand_before: string;
  on_hand_delta: string;
  on_hand_after: string;
  reserved_before: string;
  reserved_delta: string;
  reserved_after: string;
  unit: ProductUnit;
  unit_value: string;
  reason: string;
  reference_type: string;
  reference_id: string;
  actor: string | null;
  actor_name: string | null;
  actor_employee_code: string | null;
  created_at: string;
}

export interface StockMovementListParams {
  page?: number;
  page_size?: number;
  balance_id?: string;
  variant_id?: string;
  movement_type?: StockMovementType;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

interface OtpPasswordCompletePayload {
  challenge_id: string;
  code: string;
  new_password: string;
}

export interface ApiErrorDetails {
  status: number | null;
  code: string;
  message: string;
  fields: Record<string, string[]>;
  requestId: string | null;
}

interface CsrfResponse {
  csrf_token: string;
}

interface ErrorEnvelope {
  code?: unknown;
  detail?: unknown;
  message?: unknown;
  errors?: unknown;
  request_id?: unknown;
  [key: string]: unknown;
}

const baseURL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';
const unsafeMethods = new Set(['post', 'put', 'patch', 'delete']);
let csrfToken: string | null = null;
let csrfPromise: Promise<string> | null = null;

const csrfClient = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 15_000,
});

export const apiClient = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 20_000,
  headers: { Accept: 'application/json' },
});

export async function ensureCsrfToken(force = false): Promise<string> {
  if (force) csrfToken = null;
  if (csrfToken) return csrfToken;

  csrfPromise ??= csrfClient.get<CsrfResponse>('/auth/csrf/').then(({ data }) => {
    csrfToken = data.csrf_token;
    return data.csrf_token;
  });

  try {
    return await csrfPromise;
  } finally {
    csrfPromise = null;
  }
}

apiClient.interceptors.request.use(async (config) => {
  config.headers.set('Accept-Language', document.documentElement.lang || 'ar');
  config.headers.set('X-Request-ID', crypto.randomUUID());

  if (unsafeMethods.has((config.method ?? 'get').toLowerCase())) {
    config.headers.set('X-CSRFToken', await ensureCsrfToken());
  }

  return config;
});

apiClient.interceptors.response.use(undefined, async (error: AxiosError) => {
  if (error.response?.status === 403 && isCsrfFailure(error.response.data)) {
    csrfToken = null;
  }
  return Promise.reject(error);
});

export const authApi = {
  login: async (phoneNumber: string, password: string): Promise<UserSession> => {
    const response = await apiClient.post<UserSession>('/auth/login/', {
      phone_number: phoneNumber,
      password,
    });
    return response.data;
  },
  requestActivationOtp: async (phoneNumber: string, language: 'ar' | 'en') => {
    const response = await apiClient.post<OtpChallenge>('/auth/activation/request/', {
      phone_number: phoneNumber,
      language,
    });
    return response.data;
  },
  completeActivation: async (challengeId: string, code: string, newPassword: string) => {
    await apiClient.post<unknown, unknown, OtpPasswordCompletePayload>(
      '/auth/activation/complete/',
      {
        challenge_id: challengeId,
        code,
        new_password: newPassword,
      },
    );
  },
  requestPasswordResetOtp: async (phoneNumber: string, language: 'ar' | 'en') => {
    const response = await apiClient.post<OtpChallenge>('/auth/password/reset/request/', {
      phone_number: phoneNumber,
      language,
    });
    return response.data;
  },
  completePasswordReset: async (challengeId: string, code: string, newPassword: string) => {
    await apiClient.post<unknown, unknown, OtpPasswordCompletePayload>(
      '/auth/password/reset/complete/',
      {
        challenge_id: challengeId,
        code,
        new_password: newPassword,
      },
    );
  },
  me: async () => {
    const response = await apiClient.get<UserSession>('/auth/me/');
    return response.data;
  },
  logout: async () => {
    await apiClient.post('/auth/logout/');
    csrfToken = null;
  },
};

export const catalogApi = {
  getCategoryTree: async (
    organizationId: string,
    includeInactive = false,
  ): Promise<CategoryTreeNode[]> => {
    const response = await apiClient.get<CategoryTreeNode[]>(
      organizationPath(organizationId, 'catalog/categories/tree/'),
      { params: { include_inactive: includeInactive } },
    );
    return response.data;
  },
  createCategory: async (
    organizationId: string,
    payload: CategoryWritePayload,
  ): Promise<Category> => {
    const response = await apiClient.post<Category>(
      organizationPath(organizationId, 'catalog/categories/'),
      payload,
    );
    return response.data;
  },
  updateCategory: async (
    organizationId: string,
    categoryId: string,
    payload: CategoryUpdatePayload,
  ): Promise<Category> => {
    const response = await apiClient.patch<Category>(
      organizationPath(organizationId, `catalog/categories/${categoryId}/`),
      payload,
    );
    return response.data;
  },
  setCategoryActive: async (
    organizationId: string,
    categoryId: string,
    isActive: boolean,
  ): Promise<Category> => {
    const response = await apiClient.put<Category>(
      organizationPath(organizationId, `catalog/categories/${categoryId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  getBrands: async (
    organizationId: string,
    params: BrandListParams = {},
  ): Promise<PaginatedResponse<Brand>> => {
    const response = await apiClient.get<PaginatedResponse<Brand>>(
      organizationPath(organizationId, 'catalog/brands/'),
      { params },
    );
    return response.data;
  },
  createBrand: async (organizationId: string, payload: BrandWritePayload): Promise<Brand> => {
    const response = await apiClient.post<Brand>(
      organizationPath(organizationId, 'catalog/brands/'),
      payload,
    );
    return response.data;
  },
  updateBrand: async (
    organizationId: string,
    brandId: string,
    payload: BrandUpdatePayload,
  ): Promise<Brand> => {
    const response = await apiClient.patch<Brand>(
      organizationPath(organizationId, `catalog/brands/${brandId}/`),
      payload,
    );
    return response.data;
  },
  setBrandActive: async (
    organizationId: string,
    brandId: string,
    isActive: boolean,
  ): Promise<Brand> => {
    const response = await apiClient.put<Brand>(
      organizationPath(organizationId, `catalog/brands/${brandId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  getProducts: async (
    organizationId: string,
    params: ProductListParams = {},
  ): Promise<PaginatedResponse<Product>> => {
    const response = await apiClient.get<PaginatedResponse<Product>>(
      organizationPath(organizationId, 'catalog/products/'),
      { params },
    );
    return response.data;
  },
  createProduct: async (organizationId: string, payload: ProductWritePayload): Promise<Product> => {
    const response = await apiClient.post<Product>(
      organizationPath(organizationId, 'catalog/products/'),
      payload,
    );
    return response.data;
  },
  updateProduct: async (
    organizationId: string,
    productId: string,
    payload: ProductUpdatePayload,
  ): Promise<Product> => {
    const response = await apiClient.patch<Product>(
      organizationPath(organizationId, `catalog/products/${productId}/`),
      payload,
    );
    return response.data;
  },
  setProductActive: async (
    organizationId: string,
    productId: string,
    isActive: boolean,
  ): Promise<Product> => {
    const response = await apiClient.put<Product>(
      organizationPath(organizationId, `catalog/products/${productId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  getProductImages: async (organizationId: string, productId: string): Promise<ProductImage[]> => {
    const response = await apiClient.get<ProductImage[]>(
      organizationPath(organizationId, `catalog/products/${productId}/images/`),
    );
    return response.data;
  },
  uploadProductImage: async (
    organizationId: string,
    productId: string,
    file: File,
    altTextAr = '',
    altTextEn = '',
  ): Promise<ProductImage> => {
    const payload = new FormData();
    payload.append('image', file);
    payload.append('alt_text_ar', altTextAr);
    payload.append('alt_text_en', altTextEn);
    const response = await apiClient.post<ProductImage>(
      organizationPath(organizationId, `catalog/products/${productId}/images/`),
      payload,
    );
    return response.data;
  },
  updateProductImage: async (
    organizationId: string,
    productId: string,
    imageId: string,
    payload: ProductImageUpdatePayload,
  ): Promise<ProductImage> => {
    const response = await apiClient.patch<ProductImage>(
      organizationPath(organizationId, `catalog/products/${productId}/images/${imageId}/`),
      payload,
    );
    return response.data;
  },
  reorderProductImages: async (
    organizationId: string,
    productId: string,
    imageIds: string[],
    primaryImageId?: string | null,
  ): Promise<ProductImage[]> => {
    const response = await apiClient.put<ProductImage[]>(
      organizationPath(organizationId, `catalog/products/${productId}/images/order/`),
      { image_ids: imageIds, primary_image_id: primaryImageId ?? null },
    );
    return response.data;
  },
  deleteProductImage: async (
    organizationId: string,
    productId: string,
    imageId: string,
  ): Promise<void> => {
    await apiClient.delete(
      organizationPath(organizationId, `catalog/products/${productId}/images/${imageId}/`),
    );
  },
};

export const inventoryApi = {
  getBalances: async (
    organizationId: string,
    params: InventoryListParams = {},
  ): Promise<PaginatedResponse<InventoryBalance>> => {
    const response = await apiClient.get<PaginatedResponse<InventoryBalance>>(
      organizationPath(organizationId, 'inventory/balances/'),
      { params },
    );
    return response.data;
  },
  getSummary: async (organizationId: string): Promise<InventorySummary> => {
    const response = await apiClient.get<InventorySummary>(
      organizationPath(organizationId, 'inventory/summary/'),
    );
    return response.data;
  },
  adjustBalance: async (
    organizationId: string,
    balanceId: string,
    payload: { new_on_hand: string; reason: string },
  ): Promise<InventoryBalance> => {
    const response = await apiClient.post<InventoryBalance>(
      organizationPath(organizationId, `inventory/balances/${balanceId}/adjust/`),
      payload,
    );
    return response.data;
  },
  updateBalanceSettings: async (
    organizationId: string,
    balanceId: string,
    payload: { low_stock_threshold: string; nearest_expiry_date: string | null },
  ): Promise<InventoryBalance> => {
    const response = await apiClient.patch<InventoryBalance>(
      organizationPath(organizationId, `inventory/balances/${balanceId}/settings/`),
      payload,
    );
    return response.data;
  },
  getMovements: async (
    organizationId: string,
    params: StockMovementListParams = {},
  ): Promise<PaginatedResponse<StockMovement>> => {
    const response = await apiClient.get<PaginatedResponse<StockMovement>>(
      organizationPath(organizationId, 'inventory/movements/'),
      { params },
    );
    return response.data;
  },
};

export function organizationPath(organizationId: string, path: string): string {
  const normalizedPath = path.replace(/^\/+/, '');
  return `/organizations/${organizationId}/${normalizedPath}`;
}

export function normalizeApiError(error: unknown): ApiErrorDetails {
  if (!axios.isAxiosError(error)) {
    return {
      status: null,
      code: 'unexpected_error',
      message: error instanceof Error ? error.message : 'An unexpected error occurred.',
      fields: {},
      requestId: null,
    };
  }

  const payload = isRecord(error.response?.data) ? (error.response?.data as ErrorEnvelope) : {};
  const fields = extractFields(payload.errors ?? payload);
  const detail = typeof payload.detail === 'string' ? payload.detail : null;
  const message = typeof payload.message === 'string' ? payload.message : detail;

  return {
    status: error.response?.status ?? null,
    code: typeof payload.code === 'string' ? payload.code : 'request_failed',
    message: message ?? error.message,
    fields,
    requestId:
      typeof payload.request_id === 'string'
        ? payload.request_id
        : ((error.response?.headers['x-request-id'] as string | undefined) ?? null),
  };
}

export function isUnauthorized(error: unknown): boolean {
  return (
    axios.isAxiosError(error) && (error.response?.status === 401 || error.response?.status === 403)
  );
}

export async function request<T>(config: AxiosRequestConfig): Promise<T> {
  const response = await apiClient.request<T>(config);
  return response.data;
}

function isCsrfFailure(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return typeof value.detail === 'string' && value.detail.toLowerCase().includes('csrf');
}

function extractFields(value: unknown): Record<string, string[]> {
  if (!isRecord(value)) return {};

  return Object.fromEntries(
    Object.entries(value).flatMap(([key, fieldValue]) => {
      if (['code', 'detail', 'message', 'request_id', 'errors'].includes(key)) return [];
      if (Array.isArray(fieldValue)) {
        return [[key, fieldValue.map(String)]];
      }
      if (typeof fieldValue === 'string') return [[key, [fieldValue]]];
      return [];
    }),
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
