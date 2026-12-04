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

export interface StorefrontCustomerAccount {
  profile_id: string;
  phone_number: string;
  full_name: string;
  preferred_language: 'ar' | 'en';
  marketing_notifications_enabled: boolean;
  organization_id: string;
  organization_slug: string;
  organization_name_ar: string;
  organization_name_en: string;
}

export interface StorefrontCustomerAccountUpdate {
  full_name?: string;
  preferred_language?: 'ar' | 'en';
  marketing_notifications_enabled?: boolean;
}

export interface StorefrontPushDevice {
  id: string;
  platform: 'web';
  language: 'ar' | 'en';
  is_active: boolean;
  last_seen_at: string;
}

export interface StorefrontPushDeviceSummary {
  active_count: number;
  registrations: StorefrontPushDevice[];
}

export interface StorefrontDeliveryZone {
  id: string;
  name_ar: string;
  name_en: string;
  delivery_fee_syp: string;
  minimum_order_syp: string | null;
  free_delivery_threshold_syp: string | null;
}

export interface StorefrontOrderLine {
  id: string;
  variant_id: string;
  requested_quantity: string;
  fulfilled_quantity: string | null;
  unit_price_syp: string;
  line_total_syp: string;
  final_line_total_syp: string | null;
  adjustment_reason: string;
  is_removed: boolean;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sort_order: number;
}

export interface StorefrontOrderStatusEvent {
  id: string;
  from_status: OrderStatus | '';
  to_status: OrderStatus;
  reason: string;
  created_at: string;
}

export type DiscountType = 'percentage' | 'fixed_amount' | 'buy_x_get_y';
export type DiscountScope = 'order' | 'category' | 'product' | 'variant';
export type OrderDiscountSource = 'promotion' | 'coupon' | 'manual';

export interface OrderDiscount {
  id: string;
  source: OrderDiscountSource;
  source_name_ar: string;
  source_name_en: string;
  code: string;
  discount_type: DiscountType;
  amount_syp: string;
  final_amount_syp: string | null;
}

export interface StorefrontInvoiceSummary {
  id: string;
  invoice_number: string;
  status: 'issued' | 'partially_refunded' | 'refunded';
  total_syp: string;
  issued_at: string;
}

export interface StorefrontOrder {
  id: string;
  order_number: string;
  status: OrderStatus;
  payment_method: 'cash_on_delivery';
  subtotal_syp: string;
  discount_syp: string;
  delivery_fee_syp: string;
  total_syp: string;
  final_subtotal_syp: string | null;
  final_discount_syp: string | null;
  final_delivery_fee_syp: string | null;
  final_total_syp: string | null;
  notes: string;
  customer_name: string;
  customer_phone: string;
  delivery_zone_name_ar: string;
  delivery_zone_name_en: string;
  address_latitude: string;
  address_longitude: string;
  address_description: string;
  address_floor_or_landmark: string;
  rejection_reason: string;
  cancellation_reason: string;
  lines: StorefrontOrderLine[];
  status_events: StorefrontOrderStatusEvent[];
  invoice: StorefrontInvoiceSummary | null;
  discounts: OrderDiscount[];
  created_at: string;
  updated_at: string;
}

export interface StorefrontCheckoutPayload {
  idempotency_key: string;
  notes?: string;
  coupon_code?: string;
  lines: Array<{ variant_id: string; quantity: string }>;
}

export interface StorefrontCheckoutQuoteLine {
  variant_id: string;
  quantity: string;
  unit_price_syp: string;
  gross_syp: string;
  discount_syp: string;
  net_syp: string;
}

export interface StorefrontCheckoutQuoteApplication {
  source_type: OrderDiscountSource;
  source_id: string | null;
  name_ar: string;
  name_en: string;
  code: string;
  discount_type: DiscountType;
  amount_syp: string;
}

export interface StorefrontCheckoutQuote {
  subtotal_syp: string;
  discount_syp: string;
  net_products_syp: string;
  delivery_fee_syp: string;
  total_syp: string;
  minimum_order_syp: string | null;
  minimum_remaining_syp: string;
  coupon_code: string;
  lines: StorefrontCheckoutQuoteLine[];
  applications: StorefrontCheckoutQuoteApplication[];
}

export interface StorefrontCheckoutQuotePayload {
  coupon_code?: string;
  lines: Array<{ variant_id: string; quantity: string }>;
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

export interface ProductSpreadsheetChange {
  field: string;
  before: string | null;
  after: string | null;
}

export type ProductSpreadsheetRowStatus = 'ready' | 'changed' | 'unchanged' | 'error';

export interface ProductSpreadsheetRow {
  row_number: number;
  status: ProductSpreadsheetRowStatus;
  identifier: string;
  product_name: string;
  variant_name: string;
  warehouse_code: string;
  changes: ProductSpreadsheetChange[];
  errors: string[];
}

export interface ProductSpreadsheetSummary {
  total_rows: number;
  changed_rows?: number;
  unchanged_rows?: number;
  error_rows: number;
  price_changes?: number;
  stock_changes?: number;
  applied_rows?: number;
  ready_rows?: number;
  new_products?: number;
  new_variants?: number;
  applied_products?: number;
}

export interface ProductSpreadsheetResult {
  summary: ProductSpreadsheetSummary;
  rows: ProductSpreadsheetRow[];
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

export type StockCountStatus = 'draft' | 'completed' | 'cancelled';
export type StockCountScope = 'all' | 'category' | 'selected';
export type StockCountLineStatus = 'all' | 'uncounted' | 'counted' | 'variance' | 'matched';

export interface StockCountSession {
  id: string;
  code: string;
  title: string;
  warehouse: string;
  warehouse_name_ar: string;
  warehouse_name_en: string;
  warehouse_code: string;
  scope: StockCountScope;
  category: string | null;
  category_name_ar: string | null;
  category_name_en: string | null;
  status: StockCountStatus;
  snapshot_at: string;
  notes: string;
  created_by: string | null;
  created_by_name: string | null;
  completed_by: string | null;
  completed_by_name: string | null;
  completed_at: string | null;
  cancelled_by: string | null;
  cancelled_by_name: string | null;
  cancelled_at: string | null;
  cancellation_reason: string;
  line_count: number;
  counted_count: number;
  variance_count: number;
  created_at: string;
  updated_at: string;
}

export interface StockCountLine {
  id: string;
  session: string;
  balance: string;
  variant: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  expected_on_hand: string;
  reserved_at_snapshot: string;
  counted_quantity: string | null;
  difference: string | null;
  reason: string;
  counted_by: string | null;
  counted_by_name: string | null;
  counted_at: string | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface StockCountSummary {
  draft: number;
  completed: number;
  cancelled: number;
}

export interface StockCountWarehouseOption {
  id: string;
  name_ar: string;
  name_en: string;
  code: string;
  is_default: boolean;
}

export interface StockCountCategoryOption {
  id: string;
  name_ar: string;
  name_en: string;
  parent_id: string | null;
  parent_name_ar: string | null;
  parent_name_en: string | null;
}

export interface StockCountVariantOption {
  balance_id: string;
  variant_id: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  on_hand: string;
}

export interface StockCountListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: StockCountStatus;
  warehouse_id?: string;
}

export interface StockCountLineListParams {
  page?: number;
  page_size?: number;
  search?: string;
  line_status?: StockCountLineStatus;
}

export interface StockCountCreatePayload {
  warehouse_id: string;
  title: string;
  scope: StockCountScope;
  category_id?: string | null;
  variant_ids?: string[];
  notes?: string;
}

export interface StockCountLineUpdatePayload {
  line_id: string;
  counted_quantity: string | null;
  reason?: string;
}

export interface Supplier {
  id: string;
  name_ar: string;
  name_en: string;
  contact_name: string;
  phone_number: string;
  whatsapp_number: string;
  email: string;
  address_ar: string;
  address_en: string;
  notes: string;
  opening_balance_usd: string;
  outstanding_usd: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SupplierWritePayload {
  name_ar: string;
  name_en: string;
  contact_name?: string;
  phone_number?: string;
  whatsapp_number?: string;
  email?: string;
  address_ar?: string;
  address_en?: string;
  notes?: string;
  opening_balance_usd?: string;
}

export type SupplierUpdatePayload = SupplierWritePayload;

export interface SupplierListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export interface SupplierSummary {
  id: string;
  name_ar: string;
  name_en: string;
  is_active: boolean;
}

export type PurchaseInvoiceStatus = 'draft' | 'received' | 'cancelled';

export interface PurchaseInvoiceLine {
  id: string;
  variant: string;
  product_id: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  quantity: string;
  unit_cost_usd: string;
  line_total_usd: string;
  nearest_expiry_date: string | null;
  notes: string;
  sort_order: number;
}

export interface PurchaseInvoice {
  id: string;
  supplier: SupplierSummary;
  warehouse: string;
  warehouse_name_ar: string;
  warehouse_name_en: string;
  warehouse_code: string;
  supplier_invoice_number: string;
  invoice_date: string;
  status: PurchaseInvoiceStatus;
  subtotal_usd: string;
  discount_usd: string;
  total_usd: string;
  paid_usd: string;
  remaining_usd: string;
  notes: string;
  created_by: string | null;
  created_by_name: string | null;
  received_by: string | null;
  received_by_name: string | null;
  received_at: string | null;
  cancelled_by: string | null;
  cancelled_by_name: string | null;
  cancelled_at: string | null;
  cancellation_reason: string;
  lines: PurchaseInvoiceLine[];
  created_at: string;
  updated_at: string;
}

export interface PurchaseLineWritePayload {
  variant_id: string;
  quantity: string;
  unit_cost_usd: string;
  nearest_expiry_date?: string | null;
  notes?: string;
  sort_order?: number;
}

export interface PurchaseInvoiceWritePayload {
  supplier_id: string;
  warehouse_id: string;
  supplier_invoice_number?: string;
  invoice_date: string;
  discount_usd?: string;
  paid_usd?: string;
  notes?: string;
  lines: PurchaseLineWritePayload[];
}

export interface PurchaseInvoiceListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: PurchaseInvoiceStatus;
  supplier_id?: string;
}

export interface PurchaseVariantOption {
  id: string;
  product_id: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  current_cost_usd: string;
}

export interface WarehouseOption {
  id: string;
  name_ar: string;
  name_en: string;
  code: string;
  is_default: boolean;
}

export interface ProcurementSummary {
  suppliers: number;
  drafts: number;
  received: number;
  outstanding_usd: string;
}

export type OrderStatus =
  | 'new'
  | 'accepted'
  | 'picking'
  | 'ready'
  | 'out_for_delivery'
  | 'delivered'
  | 'rejected'
  | 'cancelled'
  | 'delivery_failed'
  | 'partially_returned'
  | 'returned';

export interface DeliveryZone {
  id: string;
  name_ar: string;
  name_en: string;
  delivery_fee_syp: string;
  minimum_order_syp: string | null;
  free_delivery_threshold_syp: string | null;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DeliveryZoneWritePayload {
  name_ar: string;
  name_en: string;
  delivery_fee_syp: string;
  minimum_order_syp?: string | null;
  free_delivery_threshold_syp?: string | null;
  sort_order?: number;
  is_active?: boolean;
}

export interface SalesExchangeRate {
  id: string;
  usd_to_syp: string;
  effective_at: string;
  is_active: boolean;
  created_by_code: string | null;
  created_at: string;
}

export interface CustomerAddress {
  id: string;
  delivery_zone_id: string;
  delivery_zone_name_ar: string;
  delivery_zone_name_en: string;
  latitude: string;
  longitude: string;
  description: string;
  floor_or_landmark: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CustomerAddressWritePayload {
  delivery_zone_id: string;
  latitude: string;
  longitude: string;
  description: string;
  floor_or_landmark?: string;
}

export interface Customer {
  id: string;
  full_name: string;
  phone_number: string;
  preferred_language: 'ar' | 'en';
  marketing_notifications_enabled: boolean;
  is_phone_verified: boolean;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
  address: CustomerAddress | null;
  order_count: number;
  total_spent_syp: string;
  last_order_at: string | null;
  created_at: string;
}

export interface OrderLine {
  id: string;
  variant_id: string;
  requested_quantity: string;
  reserved_quantity: string;
  fulfilled_quantity: string | null;
  original_unit_price: string;
  original_currency: ProductCurrency;
  exchange_rate_usd_to_syp: string;
  unit_price_syp: string;
  line_total_syp: string;
  final_line_total_syp: string | null;
  adjustment_reason: string;
  is_removed: boolean;
  reviewed_by_code: string | null;
  reviewed_at: string | null;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  category_name_ar: string;
  category_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sort_order: number;
}

export interface InvoiceLine {
  id: string;
  variant_id: string;
  quantity: string;
  original_unit_price: string;
  original_currency: ProductCurrency;
  exchange_rate_usd_to_syp: string;
  unit_price_syp: string;
  discount_syp: string;
  line_total_syp: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  category_name_ar: string;
  category_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sort_order: number;
  returned_quantity: string;
  remaining_returnable_quantity: string;
  refunded_amount_syp: string;
}

export type OrderReturnCondition = 'saleable' | 'damaged';

export interface OrderRefund {
  id: string;
  amount_syp: string;
  method: 'cash';
  status: 'completed';
  notes: string;
  processed_by_code: string;
  processed_at: string;
}

export interface OrderReturnLineRecord {
  id: string;
  invoice_line_id: string;
  variant_id: string;
  quantity: string;
  condition: OrderReturnCondition;
  unit_refund_syp: string;
  refund_amount_syp: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sort_order: number;
}

export interface OrderReturnRecord {
  id: string;
  return_number: string;
  reason: string;
  notes: string;
  refund_delivery_fee: boolean;
  product_refund_syp: string;
  delivery_refund_syp: string;
  total_refund_syp: string;
  processed_by_code: string;
  processed_at: string;
  lines: OrderReturnLineRecord[];
  refund: OrderRefund;
}

export interface OrderInvoice {
  id: string;
  invoice_number: string;
  status: 'issued' | 'partially_refunded' | 'refunded';
  payment_method: 'cash_on_delivery';
  exchange_rate_usd_to_syp: string;
  subtotal_syp: string;
  discount_syp: string;
  delivery_fee_syp: string;
  total_syp: string;
  customer_name: string;
  customer_phone: string;
  delivery_zone_name_ar: string;
  delivery_zone_name_en: string;
  address_latitude: string;
  address_longitude: string;
  address_description: string;
  address_floor_or_landmark: string;
  issued_by_code: string;
  issued_at: string;
  refunded_total_syp: string;
  refundable_total_syp: string;
  lines: InvoiceLine[];
}

export interface OrderStatusEvent {
  id: string;
  from_status: OrderStatus | '';
  to_status: OrderStatus;
  reason: string;
  actor_code: string | null;
  created_at: string;
}

export interface CustomerOrder {
  id: string;
  order_number: string;
  status: OrderStatus;
  branch_id: string;
  warehouse_id: string;
  customer_id: string;
  delivery_zone_id: string;
  payment_method: 'cash_on_delivery';
  exchange_rate_usd_to_syp: string;
  subtotal_syp: string;
  discount_syp: string;
  delivery_fee_syp: string;
  total_syp: string;
  delivery_zone_fee_syp: string;
  delivery_zone_free_threshold_syp: string | null;
  final_subtotal_syp: string | null;
  final_discount_syp: string | null;
  final_delivery_fee_syp: string | null;
  final_total_syp: string | null;
  prepared_subtotal_syp: string;
  prepared_discount_syp: string;
  prepared_delivery_fee_syp: string;
  prepared_total_syp: string;
  reviewed_line_count: number;
  notes: string;
  customer_name: string;
  customer_phone: string;
  delivery_zone_name_ar: string;
  delivery_zone_name_en: string;
  address_latitude: string;
  address_longitude: string;
  address_description: string;
  address_floor_or_landmark: string;
  accepted_by_code: string | null;
  accepted_at: string | null;
  picking_by_code: string | null;
  picking_at: string | null;
  ready_by_code: string | null;
  ready_at: string | null;
  rejected_by_code: string | null;
  rejected_at: string | null;
  rejection_reason: string;
  cancelled_by_code: string | null;
  cancelled_at: string | null;
  cancellation_reason: string;
  lines: OrderLine[];
  status_events: OrderStatusEvent[];
  invoice: OrderInvoice | null;
  returns: OrderReturnRecord[];
  discounts: OrderDiscount[];
  created_at: string;
  updated_at: string;
}

export interface OrderSummary {
  new: number;
  accepted: number;
  active: number;
  terminal: number;
  today_orders: number;
  today_total_syp: string;
  reserved_lines: number;
}

export type ReportPeriodPreset = 'today' | 'week' | 'month' | 'custom';

export interface DashboardReportParams {
  period: ReportPeriodPreset;
  date_from?: string;
  date_to?: string;
}

export interface DashboardReportPeriod {
  preset: ReportPeriodPreset;
  date_from: string;
  date_to: string;
  timezone: string;
}

export interface DashboardSalesMetrics {
  sales_syp: string;
  refunds_syp: string;
  net_sales_syp: string;
  orders_created: number;
  delivered_orders: number;
  cancelled_orders: number;
  rejected_orders: number;
  active_orders: number;
  average_order_value_syp: string;
  cash_collected_syp: string;
  cash_outstanding_syp: string;
  estimated_profit_syp: string | null;
  profit_visible: boolean;
  profit_is_estimated: boolean;
}

export interface DashboardInventoryMetrics {
  tracked_variants: number;
  low_stock: number;
  out_of_stock: number;
  expiring_within_30_days: number;
}

export interface DashboardProcurementMetrics {
  purchases_usd: string;
  paid_usd: string;
  period_outstanding_usd: string;
  supplier_outstanding_usd: string;
}

export interface DashboardReturnMetrics {
  return_count: number;
  returned_quantity: string;
  saleable_quantity: string;
  damaged_quantity: string;
  product_refunds_syp: string;
  delivery_refunds_syp: string;
  total_refunds_syp: string;
}

export interface DashboardMarketingMetrics {
  total_discount_syp: string;
  promotion_discount_syp: string;
  coupon_discount_syp: string;
  promotion_uses: number;
  coupon_uses: number;
}

export interface DashboardDailyMetric {
  date: string;
  sales_syp: string;
  refunds_syp: string;
  net_sales_syp: string;
  orders_created: number;
  cash_collected_syp: string;
}

export interface DashboardRankedMetric {
  name_ar: string;
  name_en: string;
  quantity: string;
  sales_syp: string;
}

export interface DashboardReport {
  period: DashboardReportPeriod;
  sales: DashboardSalesMetrics;
  inventory: DashboardInventoryMetrics;
  procurement: DashboardProcurementMetrics;
  returns: DashboardReturnMetrics;
  marketing: DashboardMarketingMetrics;
  daily_series: DashboardDailyMetric[];
  top_products: DashboardRankedMetric[];
  top_categories: DashboardRankedMetric[];
  generated_at: string;
  cache_ttl_seconds: number;
}

export interface OrderListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: OrderStatus;
}

export interface CustomerListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export interface OrderCreatePayload {
  branch_id: string;
  warehouse_id: string;
  customer_id: string;
  idempotency_key: string;
  notes?: string;
  discount_syp?: string;
  lines: Array<{ variant_id: string; quantity: string }>;
}

export interface OrderLineReviewPayload {
  lines: Array<{ line_id: string; fulfilled_quantity: string; reason?: string }>;
}

export interface Promotion {
  id: string;
  name_ar: string;
  name_en: string;
  description_ar: string;
  description_en: string;
  discount_type: DiscountType;
  scope: DiscountScope;
  value: string;
  buy_quantity: number | null;
  get_quantity: number | null;
  minimum_order_syp: string | null;
  maximum_discount_syp: string | null;
  starts_at: string;
  ends_at: string;
  priority: number;
  is_combinable_with_coupon: boolean;
  is_active: boolean;
  is_current: boolean;
  target_ids: string[];
  usage_count: number;
  created_at: string;
  updated_at: string;
}

export interface PromotionWritePayload {
  name_ar: string;
  name_en: string;
  description_ar?: string;
  description_en?: string;
  discount_type: DiscountType;
  scope: DiscountScope;
  value: string;
  buy_quantity?: number | null;
  get_quantity?: number | null;
  minimum_order_syp?: string | null;
  maximum_discount_syp?: string | null;
  starts_at: string;
  ends_at: string;
  priority?: number;
  is_combinable_with_coupon?: boolean;
  is_active?: boolean;
  target_ids?: string[];
}

export interface Coupon {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  description_ar: string;
  description_en: string;
  discount_type: Exclude<DiscountType, 'buy_x_get_y'>;
  scope: DiscountScope;
  value: string;
  minimum_order_syp: string | null;
  maximum_discount_syp: string | null;
  usage_limit_total: number | null;
  usage_limit_per_customer: number;
  starts_at: string;
  ends_at: string;
  is_combinable_with_promotions: boolean;
  is_active: boolean;
  is_current: boolean;
  target_ids: string[];
  redemption_count: number;
  created_at: string;
  updated_at: string;
}

export interface CouponWritePayload {
  code: string;
  name_ar: string;
  name_en: string;
  description_ar?: string;
  description_en?: string;
  discount_type: Exclude<DiscountType, 'buy_x_get_y'>;
  scope: DiscountScope;
  value: string;
  minimum_order_syp?: string | null;
  maximum_discount_syp?: string | null;
  usage_limit_total?: number | null;
  usage_limit_per_customer?: number;
  starts_at: string;
  ends_at: string;
  is_combinable_with_promotions?: boolean;
  is_active?: boolean;
  target_ids?: string[];
}

export interface MarketingListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export interface MarketingSummary {
  active_promotions: number;
  active_coupons: number;
  promotion_uses: number;
  coupon_uses: number;
  total_discount_syp: string;
}

export type MarketingBannerStatus = 'pending' | 'processing' | 'ready' | 'failed';
export type MarketingBannerTargetType =
  'none' | 'products' | 'offers' | 'category' | 'product' | 'external';

export interface MarketingBanner {
  id: string;
  title_ar: string;
  title_en: string;
  description_ar: string;
  description_en: string;
  button_label_ar: string;
  button_label_en: string;
  alt_text_ar: string;
  alt_text_en: string;
  desktop_url: string | null;
  mobile_url: string | null;
  original_width: number;
  original_height: number;
  desktop_width: number;
  desktop_height: number;
  mobile_width: number;
  mobile_height: number;
  status: MarketingBannerStatus;
  processing_error: string;
  target_type: MarketingBannerTargetType;
  target_category_id: string | null;
  target_product_id: string | null;
  external_url: string;
  background_color: string;
  text_color: string;
  starts_at: string;
  ends_at: string;
  sort_order: number;
  is_active: boolean;
  is_current: boolean;
  schedule_state: 'current' | 'upcoming' | 'expired';
  created_at: string;
  updated_at: string;
}

export interface MarketingBannerWritePayload {
  title_ar: string;
  title_en: string;
  description_ar?: string;
  description_en?: string;
  button_label_ar?: string;
  button_label_en?: string;
  alt_text_ar?: string;
  alt_text_en?: string;
  target_type: MarketingBannerTargetType;
  target_category_id?: string | null;
  target_product_id?: string | null;
  external_url?: string;
  background_color?: string;
  text_color?: string;
  starts_at: string;
  ends_at: string;
  sort_order?: number;
  is_active?: boolean;
}

export interface StorefrontMarketingBanner {
  id: string;
  title_ar: string;
  title_en: string;
  description_ar: string;
  description_en: string;
  button_label_ar: string;
  button_label_en: string;
  alt_text_ar: string;
  alt_text_en: string;
  desktop_url: string | null;
  mobile_url: string | null;
  desktop_width: number;
  desktop_height: number;
  mobile_width: number;
  mobile_height: number;
  background_color: string;
  text_color: string;
  target_url: string;
  is_external: boolean;
}

export interface POSRegister {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  branch: string;
  branch_name_ar: string;
  branch_name_en: string;
  warehouse: string;
  warehouse_name_ar: string;
  warehouse_name_en: string;
  is_active: boolean;
}

export interface POSRegisterWritePayload {
  code: string;
  name_ar: string;
  name_en: string;
  branch_id: string;
  warehouse_id: string;
  is_active: boolean;
}

export interface POSRegisterOption {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  branch_id?: string;
}

export interface POSRegisterOptions {
  branches: POSRegisterOption[];
  warehouses: POSRegisterOption[];
}

export interface POSAdminListParams {
  page?: number;
  page_size?: number;
  search?: string;
  date_from?: string;
  date_to?: string;
  status?: string;
  register_id?: string;
}

export type POSReportPeriodPreset = 'today' | 'week' | 'month' | 'custom';
export type POSReportExportFormat = 'xlsx' | 'pdf';

export interface POSReportExportParams {
  period: POSReportPeriodPreset;
  file_format: POSReportExportFormat;
  language: 'ar' | 'en';
  date_from?: string;
  date_to?: string;
}

export interface POSReport {
  period: {
    preset: POSReportPeriodPreset;
    date_from: string;
    date_to: string;
    timezone: string;
  };
  totals: {
    register_count: number;
    active_register_count: number;
    open_shift_count: number;
    closed_shift_count: number;
    sale_count: number;
    gross_sales_syp: string;
    discounts_syp: string;
    refunds_syp: string;
    net_sales_syp: string;
    average_sale_syp: string;
    cash_difference_syp: string;
  };
  by_register: Array<{
    register_id: string;
    code: string;
    name_ar: string;
    name_en: string;
    sale_count: number;
    gross_sales_syp: string;
    refunds_syp: string;
    net_sales_syp: string;
  }>;
  generated_at: string;
}

export type POSShiftStatus = 'open' | 'closed';

export interface POSShift {
  id: string;
  register: string;
  register_code: string;
  register_name_ar: string;
  register_name_en: string;
  cashier: string;
  cashier_code: string;
  cashier_name: string;
  status: POSShiftStatus;
  opening_cash_syp: string;
  cash_sales_syp: string;
  cash_refunds_syp: string;
  cash_in_syp: string;
  cash_out_syp: string;
  expected_cash_syp: string;
  actual_cash_syp: string | null;
  difference_syp: string | null;
  closing_note: string;
  opened_at: string;
  closed_at: string | null;
}

export interface POSProduct {
  variant_id: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  unit_price_syp: string;
  available_quantity: string;
}

export interface POSSaleInputLine {
  variant_id: string;
  quantity: string;
}

export interface POSQuoteLine {
  variant_id: string;
  quantity: string;
  unit_price_syp: string;
  gross_syp: string;
  discount_syp: string;
  net_syp: string;
}

export interface POSQuote {
  subtotal_syp: string;
  discount_syp: string;
  total_syp: string;
  lines: POSQuoteLine[];
}

export interface POSSaleLine {
  id: string;
  variant: string;
  quantity: string;
  returned_quantity: string;
  remaining_returnable_quantity: string;
  refunded_syp: string;
  original_unit_price: string;
  original_currency: 'USD' | 'SYP';
  exchange_rate_usd_to_syp: string;
  unit_price_syp: string;
  gross_syp: string;
  discount_syp: string;
  line_total_syp: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sort_order: number;
}

export type POSReturnCondition = 'saleable' | 'damaged';

export interface POSReturnLine {
  id: string;
  sale_line: string;
  variant: string;
  quantity: string;
  condition: POSReturnCondition;
  unit_refund_syp: string;
  refund_amount_syp: string;
  product_name_ar: string;
  product_name_en: string;
  variant_name_ar: string;
  variant_name_en: string;
  sku: string;
  barcode: string;
  unit: ProductUnit;
  unit_value: string;
  sort_order: number;
}

export interface POSReturn {
  id: string;
  return_number: string;
  sale: string;
  shift: string;
  reason: string;
  total_refund_syp: string;
  processed_by: string;
  processed_by_code: string;
  processed_by_name: string;
  processed_at: string;
  lines: POSReturnLine[];
}

export interface POSSale {
  id: string;
  sale_number: string;
  shift: string;
  register: string;
  register_code: string;
  warehouse: string;
  cashier: string;
  cashier_code: string;
  cashier_name: string;
  status: 'completed' | 'partially_refunded' | 'refunded';
  exchange_rate_usd_to_syp: string;
  subtotal_syp: string;
  discount_syp: string;
  total_syp: string;
  amount_tendered_syp: string;
  change_syp: string;
  refunded_syp: string;
  discount_snapshot: Array<Record<string, unknown>>;
  completed_at: string;
  lines: POSSaleLine[];
  returns: POSReturn[];
}

export interface POSCashMovement {
  id: string;
  shift: string;
  movement_type: 'sale' | 'refund' | 'cash_in' | 'cash_out';
  amount_syp: string;
  reason: string;
  sale: string | null;
  pos_return: string | null;
  performed_by_code: string;
  created_at: string;
}

export interface OrderReturnCreatePayload {
  reason: string;
  notes?: string;
  refund_delivery_fee?: boolean;
  lines: Array<{
    invoice_line_id: string;
    quantity: string;
    condition: OrderReturnCondition;
  }>;
}

export type DeliveryStatus = 'assigned' | 'out_for_delivery' | 'delivered' | 'failed';

export interface DeliveryDriver {
  id: string;
  employee_code: string;
  full_name: string;
  phone_number: string;
  branch_id: string | null;
  job_title_ar: string;
  job_title_en: string;
}

export interface DeliveryOrder {
  id: string;
  order_number: string;
  status: OrderStatus;
  customer_name: string;
  customer_phone: string;
  delivery_zone_name_ar: string;
  delivery_zone_name_en: string;
  address_latitude: string;
  address_longitude: string;
  address_description: string;
  address_floor_or_landmark: string;
  final_total_syp: string;
  ready_at: string;
  created_at: string;
}

export interface DeliveryAssignment {
  id: string;
  status: DeliveryStatus;
  order: DeliveryOrder;
  driver: DeliveryDriver;
  amount_due_syp: string;
  collected_amount_syp: string | null;
  collection_difference_syp: string | null;
  collection_note: string;
  failure_reason: string;
  assigned_by_code: string;
  assigned_at: string;
  started_by_code: string | null;
  started_at: string | null;
  completed_by_code: string | null;
  completed_at: string | null;
  failed_by_code: string | null;
  failed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DeliverySummary {
  ready_unassigned: number;
  assigned: number;
  out_for_delivery: number;
  failed: number;
  delivered_today: number;
  collected_today_syp: string;
}

export interface DeliveryListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: DeliveryStatus;
  driver_id?: string;
}

export interface AccessPermission {
  id: string;
  code: string;
  module: string;
  name_ar: string;
  name_en: string;
}

export interface AccessRole {
  id: string;
  name_ar: string;
  name_en: string;
  description_ar: string;
  description_en: string;
  is_active: boolean;
  permission_codes: string[];
  created_at: string;
  updated_at: string;
}

export interface AccessRoleWritePayload {
  name_ar: string;
  name_en: string;
  description_ar?: string;
  description_en?: string;
  permission_codes?: string[];
}

export interface AccessRoleListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export interface AccessEmployee {
  id: string;
  employee_code: string;
  phone_number: string;
  full_name: string;
  branch: string | null;
  branch_name_ar: string | null;
  branch_name_en: string | null;
  job_title_ar: string;
  job_title_en: string;
  is_active: boolean;
  hired_at: string | null;
  created_at: string;
}

export interface AccessEmployeeCreatePayload {
  phone_number: string;
  full_name: string;
  employee_code: string;
  job_title_ar?: string;
  job_title_en?: string;
  hired_at?: string | null;
}

export interface AccessEmployeeUpdatePayload {
  employee_code?: string;
  job_title_ar?: string;
  job_title_en?: string;
  hired_at?: string | null;
}

export interface AccessEmployeeListParams {
  page?: number;
  page_size?: number;
  search?: string;
  is_active?: boolean;
}

export interface AccessEmployeeRole {
  id: string;
  employee: string;
  role: string;
  role_name_ar: string;
  role_name_en: string;
  assigned_by_phone: string;
  is_active: boolean;
  expires_at: string | null;
  created_at: string;
  updated_at: string;
}

export type AuditSource = 'api' | 'admin' | 'system' | 'worker';

export interface AuditLogEntry {
  id: string;
  actor: string | null;
  actor_employee_code: string;
  actor_name: string;
  action: string;
  resource_type: string;
  resource_id: string;
  old_values: Record<string, unknown>;
  new_values: Record<string, unknown>;
  metadata: Record<string, unknown>;
  source: AuditSource;
  request_id: string | null;
  ip_address: string | null;
  user_agent: string;
  created_at: string;
}

export interface AuditLogListParams {
  page?: number;
  page_size?: number;
  search?: string;
  action?: string;
  resource_type?: string;
  resource_id?: string;
  actor_id?: string;
  event_source?: AuditSource;
  created_from?: string;
  created_to?: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface StorefrontMeta {
  organization_id: string;
  organization_slug: string;
  organization_name_ar: string;
  organization_name_en: string;
  branch_id: string;
  branch_name_ar: string;
  branch_name_en: string;
  warehouse_id: string;
  currency: 'SYP';
  exchange_rate_usd_to_syp: string | null;
}

export interface StorefrontCategoryNode {
  id: string;
  parent_id: string | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  product_count: number;
  children: StorefrontCategoryNode[];
}

export interface StorefrontVariantOptionSelection {
  option_code: string;
  value_code: string;
  value_name_ar: string;
  value_name_en: string;
  color_hex: string;
}

export interface StorefrontProductVariant {
  id: string;
  name_ar: string;
  name_en: string;
  unit: ProductUnit;
  unit_value: string;
  sale_type: ProductSaleType;
  sale_price: string;
  sale_currency: ProductCurrency;
  offer_price: string | null;
  sale_price_syp: string | null;
  offer_price_syp: string | null;
  available_quantity: string;
  sort_order: number;
  is_default: boolean;
  option_selections: StorefrontVariantOptionSelection[];
  promotion: StorefrontPromotion | null;
}

export interface StorefrontPromotion {
  id: string;
  name_ar: string;
  name_en: string;
  discount_type: Extract<DiscountType, 'percentage' | 'buy_x_get_y'>;
  value: string;
  buy_quantity: number | null;
  get_quantity: number | null;
  ends_at: string;
}

export interface StorefrontProductOptionValue {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  color_hex: string;
  sort_order: number;
}

export interface StorefrontProductOption {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  is_required: boolean;
  sort_order: number;
  values: StorefrontProductOptionValue[];
}

export interface StorefrontProductImage {
  id: string;
  alt_text_ar: string;
  alt_text_en: string;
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
}

export interface StorefrontProduct {
  id: string;
  category: Pick<StorefrontCategoryNode, 'id' | 'name_ar' | 'name_en' | 'slug'>;
  brand: Pick<Brand, 'id' | 'name_ar' | 'name_en' | 'slug'> | null;
  name_ar: string;
  name_en: string;
  slug: string;
  description_ar: string;
  description_en: string;
  options: StorefrontProductOption[];
  variants: StorefrontProductVariant[];
  images: StorefrontProductImage[];
}

export interface StorefrontProductListParams {
  page?: number;
  page_size?: number;
  search?: string;
  category?: string;
  brand?: string;
  offers?: boolean;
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
    // Django rotates the CSRF secret when a session is authenticated. Discard the
    // pre-login token so the next unsafe request obtains the rotated token.
    csrfToken = null;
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

export const accessControlApi = {
  getPermissions: async (
    organizationId: string,
    params: { page?: number; page_size?: number; module?: string } = {},
  ): Promise<PaginatedResponse<AccessPermission>> => {
    const response = await apiClient.get<PaginatedResponse<AccessPermission>>(
      organizationPath(organizationId, 'access/permissions/'),
      { params },
    );
    return response.data;
  },
  getRoles: async (
    organizationId: string,
    params: AccessRoleListParams = {},
  ): Promise<PaginatedResponse<AccessRole>> => {
    const response = await apiClient.get<PaginatedResponse<AccessRole>>(
      organizationPath(organizationId, 'access/roles/'),
      { params },
    );
    return response.data;
  },
  createRole: async (
    organizationId: string,
    payload: AccessRoleWritePayload,
  ): Promise<AccessRole> => {
    const response = await apiClient.post<AccessRole>(
      organizationPath(organizationId, 'access/roles/'),
      payload,
    );
    return response.data;
  },
  updateRole: async (
    organizationId: string,
    roleId: string,
    payload: Omit<AccessRoleWritePayload, 'permission_codes'>,
  ): Promise<AccessRole> => {
    const response = await apiClient.patch<AccessRole>(
      organizationPath(organizationId, `access/roles/${roleId}/`),
      payload,
    );
    return response.data;
  },
  setRolePermissions: async (
    organizationId: string,
    roleId: string,
    permissionCodes: string[],
  ): Promise<AccessRole> => {
    const response = await apiClient.put<AccessRole>(
      organizationPath(organizationId, `access/roles/${roleId}/permissions/`),
      { permission_codes: permissionCodes },
    );
    return response.data;
  },
  setRoleActive: async (
    organizationId: string,
    roleId: string,
    isActive: boolean,
  ): Promise<AccessRole> => {
    const response = await apiClient.put<AccessRole>(
      organizationPath(organizationId, `access/roles/${roleId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  copyRole: async (
    organizationId: string,
    roleId: string,
    payload: Omit<AccessRoleWritePayload, 'permission_codes'>,
  ): Promise<AccessRole> => {
    const response = await apiClient.post<AccessRole>(
      organizationPath(organizationId, `access/roles/${roleId}/copy/`),
      payload,
    );
    return response.data;
  },
  getEmployees: async (
    organizationId: string,
    params: AccessEmployeeListParams = {},
  ): Promise<PaginatedResponse<AccessEmployee>> => {
    const response = await apiClient.get<PaginatedResponse<AccessEmployee>>(
      organizationPath(organizationId, 'access/employees/'),
      { params },
    );
    return response.data;
  },
  createEmployee: async (
    organizationId: string,
    payload: AccessEmployeeCreatePayload,
  ): Promise<AccessEmployee> => {
    const response = await apiClient.post<AccessEmployee>(
      organizationPath(organizationId, 'access/employees/'),
      payload,
    );
    return response.data;
  },
  updateEmployee: async (
    organizationId: string,
    employeeId: string,
    payload: AccessEmployeeUpdatePayload,
  ): Promise<AccessEmployee> => {
    const response = await apiClient.patch<AccessEmployee>(
      organizationPath(organizationId, `access/employees/${employeeId}/`),
      payload,
    );
    return response.data;
  },
  setEmployeeActive: async (
    organizationId: string,
    employeeId: string,
    isActive: boolean,
  ): Promise<AccessEmployee> => {
    const response = await apiClient.put<AccessEmployee>(
      organizationPath(organizationId, `access/employees/${employeeId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  getEmployeeRoles: async (
    organizationId: string,
    employeeId: string,
  ): Promise<PaginatedResponse<AccessEmployeeRole>> => {
    const response = await apiClient.get<PaginatedResponse<AccessEmployeeRole>>(
      organizationPath(organizationId, `access/employees/${employeeId}/roles/`),
      { params: { page_size: 100 } },
    );
    return response.data;
  },
  assignEmployeeRole: async (
    organizationId: string,
    employeeId: string,
    roleId: string,
    expiresAt: string | null,
  ): Promise<AccessEmployeeRole> => {
    const response = await apiClient.post<AccessEmployeeRole>(
      organizationPath(organizationId, `access/employees/${employeeId}/roles/`),
      { role_id: roleId, expires_at: expiresAt },
    );
    return response.data;
  },
  revokeEmployeeRole: async (
    organizationId: string,
    employeeId: string,
    assignmentId: string,
  ): Promise<void> => {
    await apiClient.delete(
      organizationPath(organizationId, `access/employees/${employeeId}/roles/${assignmentId}/`),
    );
  },
};

export const auditApi = {
  getLogs: async (
    organizationId: string,
    params: AuditLogListParams = {},
  ): Promise<PaginatedResponse<AuditLogEntry>> => {
    const response = await apiClient.get<PaginatedResponse<AuditLogEntry>>(
      organizationPath(organizationId, 'audit/'),
      { params },
    );
    return response.data;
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
  downloadProductBulkUpdateWorkbook: async (organizationId: string): Promise<Blob> => {
    const response = await apiClient.get<Blob>(
      organizationPath(organizationId, 'catalog/products/bulk-update/'),
      { responseType: 'blob' },
    );
    return response.data;
  },
  previewProductBulkUpdate: async (
    organizationId: string,
    file: File,
  ): Promise<ProductSpreadsheetResult> => {
    const payload = new FormData();
    payload.append('file', file);
    payload.append('apply', 'false');
    const response = await apiClient.post<ProductSpreadsheetResult>(
      organizationPath(organizationId, 'catalog/products/bulk-update/'),
      payload,
    );
    return response.data;
  },
  applyProductBulkUpdate: async (
    organizationId: string,
    file: File,
    reason: string,
  ): Promise<ProductSpreadsheetResult> => {
    const payload = new FormData();
    payload.append('file', file);
    payload.append('apply', 'true');
    payload.append('reason', reason);
    const response = await apiClient.post<ProductSpreadsheetResult>(
      organizationPath(organizationId, 'catalog/products/bulk-update/'),
      payload,
    );
    return response.data;
  },
  downloadProductImportTemplate: async (organizationId: string): Promise<Blob> => {
    const response = await apiClient.get<Blob>(
      organizationPath(organizationId, 'catalog/products/import/'),
      { responseType: 'blob' },
    );
    return response.data;
  },
  previewProductImport: async (
    organizationId: string,
    file: File,
  ): Promise<ProductSpreadsheetResult> => {
    const payload = new FormData();
    payload.append('file', file);
    payload.append('apply', 'false');
    const response = await apiClient.post<ProductSpreadsheetResult>(
      organizationPath(organizationId, 'catalog/products/import/'),
      payload,
    );
    return response.data;
  },
  applyProductImport: async (
    organizationId: string,
    file: File,
  ): Promise<ProductSpreadsheetResult> => {
    const payload = new FormData();
    payload.append('file', file);
    payload.append('apply', 'true');
    const response = await apiClient.post<ProductSpreadsheetResult>(
      organizationPath(organizationId, 'catalog/products/import/'),
      payload,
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
  getStockCounts: async (
    organizationId: string,
    params: StockCountListParams = {},
  ): Promise<PaginatedResponse<StockCountSession>> => {
    const response = await apiClient.get<PaginatedResponse<StockCountSession>>(
      organizationPath(organizationId, 'inventory/counts/'),
      { params },
    );
    return response.data;
  },
  getStockCount: async (organizationId: string, sessionId: string): Promise<StockCountSession> => {
    const response = await apiClient.get<StockCountSession>(
      organizationPath(organizationId, `inventory/counts/${sessionId}/`),
    );
    return response.data;
  },
  createStockCount: async (
    organizationId: string,
    payload: StockCountCreatePayload,
  ): Promise<StockCountSession> => {
    const response = await apiClient.post<StockCountSession>(
      organizationPath(organizationId, 'inventory/counts/'),
      payload,
    );
    return response.data;
  },
  getStockCountLines: async (
    organizationId: string,
    sessionId: string,
    params: StockCountLineListParams = {},
  ): Promise<PaginatedResponse<StockCountLine>> => {
    const response = await apiClient.get<PaginatedResponse<StockCountLine>>(
      organizationPath(organizationId, `inventory/counts/${sessionId}/lines/`),
      { params },
    );
    return response.data;
  },
  updateStockCountLines: async (
    organizationId: string,
    sessionId: string,
    lines: StockCountLineUpdatePayload[],
  ): Promise<StockCountLine[]> => {
    const response = await apiClient.patch<StockCountLine[]>(
      organizationPath(organizationId, `inventory/counts/${sessionId}/lines/`),
      { lines },
    );
    return response.data;
  },
  completeStockCount: async (
    organizationId: string,
    sessionId: string,
  ): Promise<StockCountSession> => {
    const response = await apiClient.post<StockCountSession>(
      organizationPath(organizationId, `inventory/counts/${sessionId}/complete/`),
      { confirm: true },
    );
    return response.data;
  },
  cancelStockCount: async (
    organizationId: string,
    sessionId: string,
    reason: string,
  ): Promise<StockCountSession> => {
    const response = await apiClient.post<StockCountSession>(
      organizationPath(organizationId, `inventory/counts/${sessionId}/cancel/`),
      { reason },
    );
    return response.data;
  },
  getStockCountSummary: async (organizationId: string): Promise<StockCountSummary> => {
    const response = await apiClient.get<StockCountSummary>(
      organizationPath(organizationId, 'inventory/counts/summary/'),
    );
    return response.data;
  },
  getStockCountWarehouses: async (
    organizationId: string,
  ): Promise<PaginatedResponse<StockCountWarehouseOption>> => {
    const response = await apiClient.get<PaginatedResponse<StockCountWarehouseOption>>(
      organizationPath(organizationId, 'inventory/counts/options/warehouses/'),
      { params: { page_size: 100 } },
    );
    return response.data;
  },
  getStockCountCategories: async (
    organizationId: string,
  ): Promise<PaginatedResponse<StockCountCategoryOption>> => {
    const response = await apiClient.get<PaginatedResponse<StockCountCategoryOption>>(
      organizationPath(organizationId, 'inventory/counts/options/categories/'),
      { params: { page_size: 100 } },
    );
    return response.data;
  },
  getStockCountVariants: async (
    organizationId: string,
    warehouseId: string,
    search = '',
  ): Promise<PaginatedResponse<StockCountVariantOption>> => {
    const response = await apiClient.get<PaginatedResponse<StockCountVariantOption>>(
      organizationPath(organizationId, 'inventory/counts/options/variants/'),
      { params: { warehouse_id: warehouseId, search, page_size: 100 } },
    );
    return response.data;
  },
};

export const procurementApi = {
  getSuppliers: async (
    organizationId: string,
    params: SupplierListParams = {},
  ): Promise<PaginatedResponse<Supplier>> => {
    const response = await apiClient.get<PaginatedResponse<Supplier>>(
      organizationPath(organizationId, 'procurement/suppliers/'),
      { params },
    );
    return response.data;
  },
  createSupplier: async (
    organizationId: string,
    payload: SupplierWritePayload,
  ): Promise<Supplier> => {
    const response = await apiClient.post<Supplier>(
      organizationPath(organizationId, 'procurement/suppliers/'),
      payload,
    );
    return response.data;
  },
  updateSupplier: async (
    organizationId: string,
    supplierId: string,
    payload: SupplierUpdatePayload,
  ): Promise<Supplier> => {
    const response = await apiClient.patch<Supplier>(
      organizationPath(organizationId, `procurement/suppliers/${supplierId}/`),
      payload,
    );
    return response.data;
  },
  setSupplierActive: async (
    organizationId: string,
    supplierId: string,
    isActive: boolean,
  ): Promise<Supplier> => {
    const response = await apiClient.put<Supplier>(
      organizationPath(organizationId, `procurement/suppliers/${supplierId}/status/`),
      { is_active: isActive },
    );
    return response.data;
  },
  getInvoices: async (
    organizationId: string,
    params: PurchaseInvoiceListParams = {},
  ): Promise<PaginatedResponse<PurchaseInvoice>> => {
    const response = await apiClient.get<PaginatedResponse<PurchaseInvoice>>(
      organizationPath(organizationId, 'procurement/invoices/'),
      { params },
    );
    return response.data;
  },
  createInvoice: async (
    organizationId: string,
    payload: PurchaseInvoiceWritePayload,
  ): Promise<PurchaseInvoice> => {
    const response = await apiClient.post<PurchaseInvoice>(
      organizationPath(organizationId, 'procurement/invoices/'),
      payload,
    );
    return response.data;
  },
  updateInvoice: async (
    organizationId: string,
    invoiceId: string,
    payload: PurchaseInvoiceWritePayload,
  ): Promise<PurchaseInvoice> => {
    const response = await apiClient.patch<PurchaseInvoice>(
      organizationPath(organizationId, `procurement/invoices/${invoiceId}/`),
      payload,
    );
    return response.data;
  },
  receiveInvoice: async (
    organizationId: string,
    invoiceId: string,
    idempotencyKey: string,
  ): Promise<PurchaseInvoice> => {
    const response = await apiClient.post<PurchaseInvoice>(
      organizationPath(organizationId, `procurement/invoices/${invoiceId}/receive/`),
      { idempotency_key: idempotencyKey },
    );
    return response.data;
  },
  cancelInvoice: async (
    organizationId: string,
    invoiceId: string,
    reason: string,
  ): Promise<PurchaseInvoice> => {
    const response = await apiClient.post<PurchaseInvoice>(
      organizationPath(organizationId, `procurement/invoices/${invoiceId}/cancel/`),
      { reason },
    );
    return response.data;
  },
  getVariants: async (
    organizationId: string,
    params: { page?: number; page_size?: number; search?: string } = {},
  ): Promise<PaginatedResponse<PurchaseVariantOption>> => {
    const response = await apiClient.get<PaginatedResponse<PurchaseVariantOption>>(
      organizationPath(organizationId, 'procurement/variants/'),
      { params },
    );
    return response.data;
  },
  getWarehouses: async (organizationId: string): Promise<PaginatedResponse<WarehouseOption>> => {
    const response = await apiClient.get<PaginatedResponse<WarehouseOption>>(
      organizationPath(organizationId, 'procurement/warehouses/'),
      { params: { page_size: 100 } },
    );
    return response.data;
  },
  getSummary: async (organizationId: string): Promise<ProcurementSummary> => {
    const response = await apiClient.get<ProcurementSummary>(
      organizationPath(organizationId, 'procurement/summary/'),
    );
    return response.data;
  },
};

export const ordersApi = {
  getOrders: async (
    organizationId: string,
    params: OrderListParams = {},
  ): Promise<PaginatedResponse<CustomerOrder>> => {
    const response = await apiClient.get<PaginatedResponse<CustomerOrder>>(
      organizationPath(organizationId, 'orders/'),
      { params },
    );
    return response.data;
  },
  getOrder: async (organizationId: string, orderId: string): Promise<CustomerOrder> => {
    const response = await apiClient.get<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/`),
    );
    return response.data;
  },
  createOrder: async (
    organizationId: string,
    payload: OrderCreatePayload,
  ): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, 'orders/'),
      payload,
    );
    return response.data;
  },
  acceptOrder: async (organizationId: string, orderId: string): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/accept/`),
      {},
    );
    return response.data;
  },
  startPicking: async (organizationId: string, orderId: string): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/start-picking/`),
      {},
    );
    return response.data;
  },
  reviewLines: async (
    organizationId: string,
    orderId: string,
    payload: OrderLineReviewPayload,
  ): Promise<CustomerOrder> => {
    const response = await apiClient.patch<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/lines/`),
      payload,
    );
    return response.data;
  },
  markReady: async (organizationId: string, orderId: string): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/ready/`),
      { confirm: true },
    );
    return response.data;
  },
  getPickingReportUrl: (organizationId: string, orderId: string, language: 'ar' | 'en'): string =>
    `${baseURL.replace(/\/$/, '')}${organizationPath(
      organizationId,
      `orders/${orderId}/picking-report/?lang=${language}`,
    )}`,
  getInvoiceReportUrl: (organizationId: string, orderId: string, language: 'ar' | 'en'): string =>
    `${baseURL.replace(/\/$/, '')}${organizationPath(
      organizationId,
      `orders/${orderId}/invoice/?lang=${language}`,
    )}`,
  rejectOrder: async (
    organizationId: string,
    orderId: string,
    reason: string,
  ): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/reject/`),
      { reason },
    );
    return response.data;
  },
  cancelOrder: async (
    organizationId: string,
    orderId: string,
    reason: string,
  ): Promise<CustomerOrder> => {
    const response = await apiClient.post<CustomerOrder>(
      organizationPath(organizationId, `orders/${orderId}/cancel/`),
      { reason },
    );
    return response.data;
  },
  createReturn: async (
    organizationId: string,
    orderId: string,
    payload: OrderReturnCreatePayload,
  ): Promise<OrderReturnRecord> => {
    const response = await apiClient.post<OrderReturnRecord>(
      organizationPath(organizationId, `orders/${orderId}/returns/`),
      payload,
    );
    return response.data;
  },
  getSummary: async (organizationId: string): Promise<OrderSummary> => {
    const response = await apiClient.get<OrderSummary>(
      organizationPath(organizationId, 'orders/summary/'),
    );
    return response.data;
  },
  getCustomers: async (
    organizationId: string,
    params: CustomerListParams = {},
  ): Promise<PaginatedResponse<Customer>> => {
    const response = await apiClient.get<PaginatedResponse<Customer>>(
      organizationPath(organizationId, 'orders/customers/'),
      { params },
    );
    return response.data;
  },
  updateCustomerAddress: async (
    organizationId: string,
    customerId: string,
    payload: CustomerAddressWritePayload,
  ): Promise<CustomerAddress> => {
    const response = await apiClient.put<CustomerAddress>(
      organizationPath(organizationId, `orders/customers/${customerId}/address/`),
      payload,
    );
    return response.data;
  },
  getZones: async (
    organizationId: string,
    params: { page?: number; page_size?: number; search?: string; is_active?: boolean } = {},
  ): Promise<PaginatedResponse<DeliveryZone>> => {
    const response = await apiClient.get<PaginatedResponse<DeliveryZone>>(
      organizationPath(organizationId, 'orders/zones/'),
      { params },
    );
    return response.data;
  },
  createZone: async (
    organizationId: string,
    payload: DeliveryZoneWritePayload,
  ): Promise<DeliveryZone> => {
    const response = await apiClient.post<DeliveryZone>(
      organizationPath(organizationId, 'orders/zones/'),
      payload,
    );
    return response.data;
  },
  updateZone: async (
    organizationId: string,
    zoneId: string,
    payload: Partial<DeliveryZoneWritePayload>,
  ): Promise<DeliveryZone> => {
    const response = await apiClient.patch<DeliveryZone>(
      organizationPath(organizationId, `orders/zones/${zoneId}/`),
      payload,
    );
    return response.data;
  },
  getExchangeRate: async (organizationId: string): Promise<SalesExchangeRate | null> => {
    const response = await apiClient.get<SalesExchangeRate | null>(
      organizationPath(organizationId, 'orders/exchange-rate/'),
    );
    return response.data;
  },
  setExchangeRate: async (organizationId: string, usdToSyp: string): Promise<SalesExchangeRate> => {
    const response = await apiClient.put<SalesExchangeRate>(
      organizationPath(organizationId, 'orders/exchange-rate/'),
      { usd_to_syp: usdToSyp },
    );
    return response.data;
  },
};

export const reportsApi = {
  getDashboard: async (
    organizationId: string,
    params: DashboardReportParams,
  ): Promise<DashboardReport> => {
    const response = await apiClient.get<DashboardReport>(
      organizationPath(organizationId, 'reports/dashboard/'),
      { params },
    );
    return response.data;
  },
};

function marketingBannerFormData(payload: MarketingBannerWritePayload, image?: File): FormData {
  const formData = new FormData();
  for (const [key, value] of Object.entries(payload)) {
    if (value === undefined) continue;
    formData.append(key, value === null ? '' : String(value));
  }
  if (image) formData.append('image', image);
  return formData;
}

export const marketingApi = {
  getPromotions: async (
    organizationId: string,
    params: MarketingListParams = {},
  ): Promise<PaginatedResponse<Promotion>> => {
    const response = await apiClient.get<PaginatedResponse<Promotion>>(
      organizationPath(organizationId, 'marketing/promotions/'),
      { params },
    );
    return response.data;
  },
  createPromotion: async (
    organizationId: string,
    payload: PromotionWritePayload,
  ): Promise<Promotion> => {
    const response = await apiClient.post<Promotion>(
      organizationPath(organizationId, 'marketing/promotions/'),
      payload,
    );
    return response.data;
  },
  updatePromotion: async (
    organizationId: string,
    promotionId: string,
    payload: Partial<PromotionWritePayload>,
  ): Promise<Promotion> => {
    const response = await apiClient.patch<Promotion>(
      organizationPath(organizationId, `marketing/promotions/${promotionId}/`),
      payload,
    );
    return response.data;
  },
  getCoupons: async (
    organizationId: string,
    params: MarketingListParams = {},
  ): Promise<PaginatedResponse<Coupon>> => {
    const response = await apiClient.get<PaginatedResponse<Coupon>>(
      organizationPath(organizationId, 'marketing/coupons/'),
      { params },
    );
    return response.data;
  },
  createCoupon: async (organizationId: string, payload: CouponWritePayload): Promise<Coupon> => {
    const response = await apiClient.post<Coupon>(
      organizationPath(organizationId, 'marketing/coupons/'),
      payload,
    );
    return response.data;
  },
  updateCoupon: async (
    organizationId: string,
    couponId: string,
    payload: Partial<CouponWritePayload>,
  ): Promise<Coupon> => {
    const response = await apiClient.patch<Coupon>(
      organizationPath(organizationId, `marketing/coupons/${couponId}/`),
      payload,
    );
    return response.data;
  },
  getBanners: async (
    organizationId: string,
    params: MarketingListParams = {},
  ): Promise<PaginatedResponse<MarketingBanner>> => {
    const response = await apiClient.get<PaginatedResponse<MarketingBanner>>(
      organizationPath(organizationId, 'marketing/banners/'),
      { params },
    );
    return response.data;
  },
  createBanner: async (
    organizationId: string,
    payload: MarketingBannerWritePayload,
    image: File,
  ): Promise<MarketingBanner> => {
    const response = await apiClient.post<MarketingBanner>(
      organizationPath(organizationId, 'marketing/banners/'),
      marketingBannerFormData(payload, image),
    );
    return response.data;
  },
  updateBanner: async (
    organizationId: string,
    bannerId: string,
    payload: MarketingBannerWritePayload,
    image?: File | null,
  ): Promise<MarketingBanner> => {
    const response = await apiClient.patch<MarketingBanner>(
      organizationPath(organizationId, `marketing/banners/${bannerId}/`),
      marketingBannerFormData(payload, image ?? undefined),
    );
    return response.data;
  },
  setBannerActive: async (
    organizationId: string,
    bannerId: string,
    isActive: boolean,
  ): Promise<MarketingBanner> => {
    const response = await apiClient.patch<MarketingBanner>(
      organizationPath(organizationId, `marketing/banners/${bannerId}/`),
      { is_active: isActive },
    );
    return response.data;
  },
  deleteBanner: async (organizationId: string, bannerId: string): Promise<void> => {
    await apiClient.delete(organizationPath(organizationId, `marketing/banners/${bannerId}/`));
  },
  getSummary: async (organizationId: string): Promise<MarketingSummary> => {
    const response = await apiClient.get<MarketingSummary>(
      organizationPath(organizationId, 'marketing/summary/'),
    );
    return response.data;
  },
};

export const deliveryApi = {
  getSummary: async (organizationId: string): Promise<DeliverySummary> => {
    const response = await apiClient.get<DeliverySummary>(
      organizationPath(organizationId, 'delivery/summary/'),
    );
    return response.data;
  },
  getDrivers: async (
    organizationId: string,
    params: { page?: number; page_size?: number; search?: string } = {},
  ): Promise<PaginatedResponse<DeliveryDriver>> => {
    const response = await apiClient.get<PaginatedResponse<DeliveryDriver>>(
      organizationPath(organizationId, 'delivery/drivers/'),
      { params },
    );
    return response.data;
  },
  getReadyOrders: async (
    organizationId: string,
    params: { page?: number; page_size?: number } = {},
  ): Promise<PaginatedResponse<DeliveryOrder>> => {
    const response = await apiClient.get<PaginatedResponse<DeliveryOrder>>(
      organizationPath(organizationId, 'delivery/ready-orders/'),
      { params },
    );
    return response.data;
  },
  getAssignments: async (
    organizationId: string,
    params: DeliveryListParams = {},
  ): Promise<PaginatedResponse<DeliveryAssignment>> => {
    const response = await apiClient.get<PaginatedResponse<DeliveryAssignment>>(
      organizationPath(organizationId, 'delivery/assignments/'),
      { params },
    );
    return response.data;
  },
  getMyAssignments: async (
    organizationId: string,
    params: DeliveryListParams = {},
  ): Promise<PaginatedResponse<DeliveryAssignment>> => {
    const response = await apiClient.get<PaginatedResponse<DeliveryAssignment>>(
      organizationPath(organizationId, 'delivery/my-assignments/'),
      { params },
    );
    return response.data;
  },
  assignOrder: async (
    organizationId: string,
    orderId: string,
    driverId: string,
  ): Promise<DeliveryAssignment> => {
    const response = await apiClient.post<DeliveryAssignment>(
      organizationPath(organizationId, 'delivery/assignments/'),
      { order_id: orderId, driver_id: driverId },
    );
    return response.data;
  },
  startDelivery: async (
    organizationId: string,
    assignmentId: string,
  ): Promise<DeliveryAssignment> => {
    const response = await apiClient.post<DeliveryAssignment>(
      organizationPath(organizationId, `delivery/assignments/${assignmentId}/start/`),
      {},
    );
    return response.data;
  },
  completeDelivery: async (
    organizationId: string,
    assignmentId: string,
    collectedAmountSyp: string,
    collectionNote: string,
  ): Promise<DeliveryAssignment> => {
    const response = await apiClient.post<DeliveryAssignment>(
      organizationPath(organizationId, `delivery/assignments/${assignmentId}/complete/`),
      { collected_amount_syp: collectedAmountSyp, collection_note: collectionNote },
    );
    return response.data;
  },
  failDelivery: async (
    organizationId: string,
    assignmentId: string,
    reason: string,
  ): Promise<DeliveryAssignment> => {
    const response = await apiClient.post<DeliveryAssignment>(
      organizationPath(organizationId, `delivery/assignments/${assignmentId}/fail/`),
      { reason },
    );
    return response.data;
  },
};

export const posApi = {
  getAdminRegisters: async (
    organizationId: string,
    params: POSAdminListParams = {},
  ): Promise<PaginatedResponse<POSRegister>> => {
    const response = await apiClient.get<PaginatedResponse<POSRegister>>(
      organizationPath(organizationId, 'pos/admin/registers/'),
      { params },
    );
    return response.data;
  },
  getRegisterOptions: async (organizationId: string): Promise<POSRegisterOptions> => {
    const response = await apiClient.get<POSRegisterOptions>(
      organizationPath(organizationId, 'pos/admin/register-options/'),
    );
    return response.data;
  },
  createRegister: async (
    organizationId: string,
    payload: POSRegisterWritePayload,
  ): Promise<POSRegister> => {
    const response = await apiClient.post<POSRegister>(
      organizationPath(organizationId, 'pos/admin/registers/'),
      payload,
    );
    return response.data;
  },
  updateRegister: async (
    organizationId: string,
    registerId: string,
    payload: POSRegisterWritePayload,
  ): Promise<POSRegister> => {
    const response = await apiClient.put<POSRegister>(
      organizationPath(organizationId, `pos/admin/registers/${registerId}/`),
      payload,
    );
    return response.data;
  },
  getAdminShifts: async (
    organizationId: string,
    params: POSAdminListParams = {},
  ): Promise<PaginatedResponse<POSShift>> => {
    const response = await apiClient.get<PaginatedResponse<POSShift>>(
      organizationPath(organizationId, 'pos/admin/shifts/'),
      { params },
    );
    return response.data;
  },
  getAdminSales: async (
    organizationId: string,
    params: POSAdminListParams = {},
  ): Promise<PaginatedResponse<POSSale>> => {
    const response = await apiClient.get<PaginatedResponse<POSSale>>(
      organizationPath(organizationId, 'pos/admin/sales/'),
      { params },
    );
    return response.data;
  },
  getAdminReport: async (
    organizationId: string,
    params: {
      period: POSReportPeriodPreset;
      date_from?: string;
      date_to?: string;
    },
  ): Promise<POSReport> => {
    const response = await apiClient.get<POSReport>(
      organizationPath(organizationId, 'pos/admin/report/'),
      { params },
    );
    return response.data;
  },
  downloadAdminReport: async (
    organizationId: string,
    params: POSReportExportParams,
  ): Promise<Blob> => {
    const response = await apiClient.get<Blob>(
      organizationPath(organizationId, 'pos/admin/report/export/'),
      { params, responseType: 'blob' },
    );
    return response.data;
  },
  getRegisters: async (organizationId: string): Promise<POSRegister[]> => {
    const response = await apiClient.get<POSRegister[]>(
      organizationPath(organizationId, 'pos/registers/'),
    );
    return response.data;
  },
  getCurrentShift: async (organizationId: string): Promise<POSShift | null> => {
    const response = await apiClient.get<POSShift | null>(
      organizationPath(organizationId, 'pos/shifts/current/'),
    );
    return response.data;
  },
  openShift: async (
    organizationId: string,
    registerId: string,
    openingCashSyp: string,
  ): Promise<POSShift> => {
    const response = await apiClient.post<POSShift>(
      organizationPath(organizationId, 'pos/shifts/open/'),
      { register_id: registerId, opening_cash_syp: openingCashSyp },
    );
    return response.data;
  },
  closeShift: async (
    organizationId: string,
    shiftId: string,
    actualCashSyp: string,
    closingNote: string,
  ): Promise<POSShift> => {
    const response = await apiClient.post<POSShift>(
      organizationPath(organizationId, `pos/shifts/${shiftId}/close/`),
      { actual_cash_syp: actualCashSyp, closing_note: closingNote },
    );
    return response.data;
  },
  recordCashMovement: async (
    organizationId: string,
    shiftId: string,
    payload: { movement_type: 'cash_in' | 'cash_out'; amount_syp: string; reason: string },
  ): Promise<POSCashMovement> => {
    const response = await apiClient.post<POSCashMovement>(
      organizationPath(organizationId, `pos/shifts/${shiftId}/cash-movements/`),
      payload,
    );
    return response.data;
  },
  scanProduct: async (
    organizationId: string,
    registerId: string,
    barcode: string,
  ): Promise<POSProduct | null> => {
    const response = await apiClient.get<POSProduct[]>(
      organizationPath(organizationId, 'pos/products/'),
      { params: { register_id: registerId, barcode } },
    );
    return response.data[0] ?? null;
  },
  searchProducts: async (
    organizationId: string,
    registerId: string,
    search: string,
  ): Promise<PaginatedResponse<POSProduct>> => {
    const response = await apiClient.get<PaginatedResponse<POSProduct>>(
      organizationPath(organizationId, 'pos/products/'),
      { params: { register_id: registerId, search, page_size: 20 } },
    );
    return response.data;
  },
  quoteSale: async (
    organizationId: string,
    shiftId: string,
    lines: POSSaleInputLine[],
  ): Promise<POSQuote> => {
    const response = await apiClient.post<POSQuote>(
      organizationPath(organizationId, 'pos/sales/quote/'),
      { shift_id: shiftId, lines },
    );
    return response.data;
  },
  createSale: async (
    organizationId: string,
    payload: {
      shift_id: string;
      idempotency_key: string;
      amount_tendered_syp: string;
      lines: POSSaleInputLine[];
    },
  ): Promise<POSSale> => {
    const response = await apiClient.post<POSSale>(
      organizationPath(organizationId, 'pos/sales/'),
      payload,
    );
    return response.data;
  },
  getSale: async (organizationId: string, saleId: string): Promise<POSSale> => {
    const response = await apiClient.get<POSSale>(
      organizationPath(organizationId, `pos/sales/${saleId}/`),
    );
    return response.data;
  },
  getSales: async (organizationId: string, search: string): Promise<PaginatedResponse<POSSale>> => {
    const response = await apiClient.get<PaginatedResponse<POSSale>>(
      organizationPath(organizationId, 'pos/sales/'),
      { params: { search, page_size: 20 } },
    );
    return response.data;
  },
  createReturn: async (
    organizationId: string,
    saleId: string,
    payload: {
      shift_id: string;
      reason: string;
      lines: Array<{
        sale_line_id: string;
        quantity: string;
        condition: POSReturnCondition;
      }>;
    },
  ): Promise<POSReturn> => {
    const response = await apiClient.post<POSReturn>(
      organizationPath(organizationId, `pos/sales/${saleId}/returns/`),
      payload,
    );
    return response.data;
  },
};

export const storefrontApi = {
  getBanners: async (organizationSlug: string): Promise<StorefrontMarketingBanner[]> => {
    const response = await apiClient.get<StorefrontMarketingBanner[]>(
      storefrontPath(organizationSlug, 'banners/'),
    );
    return response.data;
  },
  getMeta: async (organizationSlug: string): Promise<StorefrontMeta> => {
    const response = await apiClient.get<StorefrontMeta>(storefrontPath(organizationSlug, 'meta/'));
    return response.data;
  },
  getCategories: async (organizationSlug: string): Promise<StorefrontCategoryNode[]> => {
    const response = await apiClient.get<StorefrontCategoryNode[]>(
      storefrontPath(organizationSlug, 'categories/'),
    );
    return response.data;
  },
  getProducts: async (
    organizationSlug: string,
    params: StorefrontProductListParams = {},
  ): Promise<PaginatedResponse<StorefrontProduct>> => {
    const response = await apiClient.get<PaginatedResponse<StorefrontProduct>>(
      storefrontPath(organizationSlug, 'products/'),
      { params },
    );
    return response.data;
  },
  getProduct: async (organizationSlug: string, productSlug: string): Promise<StorefrontProduct> => {
    const response = await apiClient.get<StorefrontProduct>(
      storefrontPath(organizationSlug, `products/${productSlug}/`),
    );
    return response.data;
  },
  ensureCustomerAccount: async (organizationSlug: string): Promise<StorefrontCustomerAccount> => {
    const response = await apiClient.put<StorefrontCustomerAccount>(
      storefrontPath(organizationSlug, 'account/'),
    );
    return response.data;
  },
  getCustomerAccount: async (organizationSlug: string): Promise<StorefrontCustomerAccount> => {
    const response = await apiClient.get<StorefrontCustomerAccount>(
      storefrontPath(organizationSlug, 'account/'),
    );
    return response.data;
  },
  updateCustomerAccount: async (
    organizationSlug: string,
    payload: StorefrontCustomerAccountUpdate,
  ): Promise<StorefrontCustomerAccount> => {
    const response = await apiClient.patch<StorefrontCustomerAccount>(
      storefrontPath(organizationSlug, 'account/'),
      payload,
    );
    return response.data;
  },
  getPushDevices: async (organizationSlug: string): Promise<StorefrontPushDeviceSummary> => {
    const response = await apiClient.get<StorefrontPushDeviceSummary>(
      storefrontPath(organizationSlug, 'push/devices/'),
    );
    return response.data;
  },
  registerPushDevice: async (
    organizationSlug: string,
    installationId: string,
    language: 'ar' | 'en',
  ): Promise<StorefrontPushDevice> => {
    const response = await apiClient.post<StorefrontPushDevice>(
      storefrontPath(organizationSlug, 'push/devices/'),
      { installation_id: installationId, language },
    );
    return response.data;
  },
  unregisterPushDevice: async (organizationSlug: string, installationId: string): Promise<void> => {
    await apiClient.delete(storefrontPath(organizationSlug, 'push/devices/'), {
      data: { installation_id: installationId },
    });
  },
  getDeliveryZones: async (organizationSlug: string): Promise<StorefrontDeliveryZone[]> => {
    const response = await apiClient.get<StorefrontDeliveryZone[]>(
      storefrontPath(organizationSlug, 'delivery-zones/'),
    );
    return response.data;
  },
  getCustomerAddress: async (organizationSlug: string): Promise<CustomerAddress | null> => {
    const response = await apiClient.get<CustomerAddress | null>(
      storefrontPath(organizationSlug, 'address/'),
    );
    return response.data;
  },
  saveCustomerAddress: async (
    organizationSlug: string,
    payload: CustomerAddressWritePayload,
  ): Promise<CustomerAddress> => {
    const response = await apiClient.put<CustomerAddress>(
      storefrontPath(organizationSlug, 'address/'),
      payload,
    );
    return response.data;
  },
  getCustomerOrders: async (
    organizationSlug: string,
    params: { page?: number; page_size?: number } = {},
  ): Promise<PaginatedResponse<StorefrontOrder>> => {
    const response = await apiClient.get<PaginatedResponse<StorefrontOrder>>(
      storefrontPath(organizationSlug, 'orders/'),
      { params },
    );
    return response.data;
  },
  getCustomerOrder: async (organizationSlug: string, orderId: string): Promise<StorefrontOrder> => {
    const response = await apiClient.get<StorefrontOrder>(
      storefrontPath(organizationSlug, `orders/${orderId}/`),
    );
    return response.data;
  },
  createCustomerOrder: async (
    organizationSlug: string,
    payload: StorefrontCheckoutPayload,
  ): Promise<StorefrontOrder> => {
    const response = await apiClient.post<StorefrontOrder>(
      storefrontPath(organizationSlug, 'orders/'),
      payload,
    );
    return response.data;
  },
  quoteCheckout: async (
    organizationSlug: string,
    payload: StorefrontCheckoutQuotePayload,
  ): Promise<StorefrontCheckoutQuote> => {
    const response = await apiClient.post<StorefrontCheckoutQuote>(
      storefrontPath(organizationSlug, 'checkout/quote/'),
      payload,
    );
    return response.data;
  },
};

export function storefrontPath(organizationSlug: string, path: string): string {
  const normalizedPath = path.replace(/^\/+/, '');
  return `/storefront/${organizationSlug}/${normalizedPath}`;
}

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
