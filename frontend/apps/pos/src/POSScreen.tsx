import AddCardRoundedIcon from '@mui/icons-material/AddCardRounded';
import AddRoundedIcon from '@mui/icons-material/AddRounded';
import BarcodeReaderIcon from '@mui/icons-material/BarcodeReader';
import CloseRoundedIcon from '@mui/icons-material/CloseRounded';
import LanguageRoundedIcon from '@mui/icons-material/LanguageRounded';
import LogoutRoundedIcon from '@mui/icons-material/LogoutRounded';
import PaymentsRoundedIcon from '@mui/icons-material/PaymentsRounded';
import PointOfSaleRoundedIcon from '@mui/icons-material/PointOfSaleRounded';
import PrintRoundedIcon from '@mui/icons-material/PrintRounded';
import RemoveRoundedIcon from '@mui/icons-material/RemoveRounded';
import AssignmentReturnRoundedIcon from '@mui/icons-material/AssignmentReturnRounded';
import SearchRoundedIcon from '@mui/icons-material/SearchRounded';
import DeleteOutlineRoundedIcon from '@mui/icons-material/DeleteOutlineRounded';
import {
  Alert,
  AppBar,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  IconButton,
  InputAdornment,
  InputLabel,
  LinearProgress,
  MenuItem,
  Paper,
  Select,
  Skeleton,
  Stack,
  TextField,
  Toolbar,
  Tooltip,
  Typography,
} from '@mui/material';
import {
  authApi,
  normalizeApiError,
  posApi,
  type EmployeeMembership,
  type POSProduct,
  type POSReturn,
  type POSSale,
  type POSShift,
  type UserSession,
} from '@royalmarket/api-client';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react';

import { addProduct, localSubtotal, removeProduct, updateQuantity, type CartItem } from '@/cart';
import { tr, type POSLanguage } from '@/language';
import { ReturnDialog, ReturnReceiptDialog } from '@/ReturnDialog';

interface POSScreenProps {
  language: POSLanguage;
  onLanguageChange: (language: POSLanguage) => void;
  session: UserSession;
  membership: EmployeeMembership;
  onSignedOut: () => void;
}

export function POSScreen({
  language,
  onLanguageChange,
  session,
  membership,
  onSignedOut,
}: POSScreenProps) {
  const queryClient = useQueryClient();
  const organizationId = membership.organization.id;
  const shiftQuery = useQuery({
    queryKey: ['pos', organizationId, 'current-shift'],
    queryFn: () => posApi.getCurrentShift(organizationId),
    refetchInterval: 30_000,
  });
  const logout = useMutation({
    mutationFn: authApi.logout,
    onSuccess: onSignedOut,
  });

  const header = (
    <AppBar position="static" elevation={0} className="pos-appbar">
      <Toolbar className="pos-toolbar">
        <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
          <Box className="pos-logo">
            <PointOfSaleRoundedIcon />
          </Box>
          <Box>
            <Typography variant="h6">Royal Market POS</Typography>
            <Typography variant="caption" className="pos-header-muted">
              {language === 'ar'
                ? membership.organization.name_ar
                : membership.organization.name_en}
            </Typography>
          </Box>
        </Stack>
        <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
          {shiftQuery.data ? (
            <Chip
              className="shift-chip"
              label={`${tr(language, 'وردية', 'Shift')} ${shiftQuery.data.register_code}`}
              size="small"
            />
          ) : null}
          <Typography className="cashier-name" variant="body2">
            {session.full_name}
          </Typography>
          <Tooltip title={tr(language, 'تغيير اللغة', 'Change language')}>
            <IconButton
              color="inherit"
              onClick={() => onLanguageChange(language === 'ar' ? 'en' : 'ar')}
            >
              <LanguageRoundedIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title={tr(language, 'تسجيل الخروج', 'Sign out')}>
            <IconButton color="inherit" disabled={logout.isPending} onClick={() => logout.mutate()}>
              <LogoutRoundedIcon />
            </IconButton>
          </Tooltip>
        </Stack>
      </Toolbar>
    </AppBar>
  );

  if (shiftQuery.isPending) {
    return (
      <Box className="pos-shell">
        {header}
        <Box className="pos-loading">
          <Skeleton variant="rounded" width="min(560px, 90vw)" height={320} />
        </Box>
      </Box>
    );
  }
  if (shiftQuery.isError) {
    return (
      <Box className="pos-shell">
        {header}
        <Box className="pos-loading">
          <Alert
            severity="error"
            action={
              <Button color="inherit" onClick={() => void shiftQuery.refetch()}>
                {tr(language, 'إعادة المحاولة', 'Retry')}
              </Button>
            }
          >
            {normalizeApiError(shiftQuery.error).message}
          </Alert>
        </Box>
      </Box>
    );
  }

  return (
    <Box className="pos-shell">
      {header}
      {shiftQuery.data ? (
        <SaleWorkspace
          language={language}
          membership={membership}
          shift={shiftQuery.data}
          onShiftChanged={() =>
            queryClient.invalidateQueries({ queryKey: ['pos', organizationId, 'current-shift'] })
          }
        />
      ) : (
        <OpenShiftPanel
          language={language}
          membership={membership}
          onOpened={() =>
            queryClient.invalidateQueries({ queryKey: ['pos', organizationId, 'current-shift'] })
          }
        />
      )}
    </Box>
  );
}

function OpenShiftPanel({
  language,
  membership,
  onOpened,
}: {
  language: POSLanguage;
  membership: EmployeeMembership;
  onOpened: () => Promise<unknown>;
}) {
  const organizationId = membership.organization.id;
  const registers = useQuery({
    queryKey: ['pos', organizationId, 'registers'],
    queryFn: () => posApi.getRegisters(organizationId),
  });
  const [registerId, setRegisterId] = useState('');
  const [openingCash, setOpeningCash] = useState('0');
  const selectedRegisterId = registerId || registers.data?.[0]?.id || '';
  const openShift = useMutation({
    mutationFn: () => posApi.openShift(organizationId, selectedRegisterId, openingCash),
    onSuccess: () => void onOpened(),
  });

  return (
    <Box component="main" className="open-shift-page">
      <Paper className="open-shift-card" elevation={0}>
        <Box className="open-shift-icon">
          <PaymentsRoundedIcon />
        </Box>
        <Typography variant="h4">{tr(language, 'فتح وردية جديدة', 'Open a new shift')}</Typography>
        <Typography color="text.secondary">
          {tr(
            language,
            'اختر جهاز الكاشير وسجّل النقد الموجود في الدرج قبل بدء البيع.',
            'Select the register and count the opening cash before selling.',
          )}
        </Typography>
        {registers.isError || openShift.error ? (
          <Alert severity="error">
            {normalizeApiError(registers.error ?? openShift.error).message}
          </Alert>
        ) : null}
        {registers.isPending ? (
          <Stack spacing={2} sx={{ width: '100%' }}>
            <Skeleton height={56} />
            <Skeleton height={56} />
          </Stack>
        ) : (
          <Stack
            component="form"
            spacing={2}
            sx={{ width: '100%' }}
            onSubmit={(event) => {
              event.preventDefault();
              if (selectedRegisterId) openShift.mutate();
            }}
          >
            <FormControl fullWidth size="small">
              <InputLabel>{tr(language, 'جهاز الكاشير', 'Register')}</InputLabel>
              <Select
                value={selectedRegisterId}
                label={tr(language, 'جهاز الكاشير', 'Register')}
                onChange={(event) => setRegisterId(event.target.value)}
              >
                {registers.data?.map((register) => (
                  <MenuItem key={register.id} value={register.id}>
                    {register.code} — {language === 'ar' ? register.name_ar : register.name_en}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <TextField
              label={tr(language, 'الرصيد الافتتاحي (ل.س)', 'Opening cash (SYP)')}
              type="number"
              value={openingCash}
              onChange={(event) => setOpeningCash(event.target.value)}
              slotProps={{ htmlInput: { min: 0, step: 1 } }}
            />
            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={!selectedRegisterId || openShift.isPending}
            >
              {openShift.isPending
                ? tr(language, 'جارٍ فتح الوردية…', 'Opening shift…')
                : tr(language, 'فتح الوردية وبدء البيع', 'Open shift and start selling')}
            </Button>
          </Stack>
        )}
      </Paper>
    </Box>
  );
}

function SaleWorkspace({
  language,
  membership,
  shift,
  onShiftChanged,
}: {
  language: POSLanguage;
  membership: EmployeeMembership;
  shift: POSShift;
  onShiftChanged: () => Promise<unknown>;
}) {
  const organizationId = membership.organization.id;
  const queryClient = useQueryClient();
  const barcodeRef = useRef<HTMLInputElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [barcode, setBarcode] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [notice, setNotice] = useState<{
    severity: 'success' | 'warning' | 'error';
    text: string;
  }>();
  const [paymentOpen, setPaymentOpen] = useState(false);
  const [cashOpen, setCashOpen] = useState(false);
  const [returnOpen, setReturnOpen] = useState(false);
  const [closeOpen, setCloseOpen] = useState(false);
  const [receipt, setReceipt] = useState<POSSale | null>(null);
  const [returnReceipt, setReturnReceipt] = useState<POSReturn | null>(null);

  const focusBarcode = useCallback(() => barcodeRef.current?.focus(), []);
  useEffect(() => focusBarcode(), [focusBarcode]);
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (event.key === 'F2' && cart.length) {
        event.preventDefault();
        setPaymentOpen(true);
      }
      if (event.key === 'F4') {
        event.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [cart.length]);

  const scan = useMutation({
    mutationFn: (value: string) => posApi.scanProduct(organizationId, shift.register, value),
    onSuccess: (product) => {
      if (!product) {
        setNotice({
          severity: 'warning',
          text: tr(language, 'الباركود غير معروف.', 'Unknown barcode.'),
        });
        return;
      }
      setCart((items) => addProduct(items, product));
      setNotice({
        severity: product.sale_type === 'weight' ? 'warning' : 'success',
        text:
          product.sale_type === 'weight'
            ? tr(language, 'أدخل الوزن الحقيقي للمنتج.', 'Enter the actual product weight.')
            : tr(language, 'تمت إضافة المنتج.', 'Product added.'),
      });
    },
    onError: (error) => setNotice({ severity: 'error', text: normalizeApiError(error).message }),
    onSettled: () => {
      setBarcode('');
      window.setTimeout(focusBarcode, 0);
    },
  });
  const search = useQuery({
    queryKey: ['pos', organizationId, 'products', shift.register, searchTerm],
    queryFn: () => posApi.searchProducts(organizationId, shift.register, searchTerm),
    enabled: searchTerm.length >= 2,
  });

  const submitBarcode = (event: FormEvent) => {
    event.preventDefault();
    const value = barcode.trim();
    if (value) scan.mutate(value);
  };
  const addSearchProduct = (product: POSProduct) => {
    setCart((items) => addProduct(items, product));
    setSearchInput('');
    setSearchTerm('');
    focusBarcode();
  };
  const invalidateShift = async () => {
    await onShiftChanged();
    await queryClient.invalidateQueries({ queryKey: ['pos', organizationId, 'products'] });
  };

  return (
    <Box component="main" className="sale-workspace">
      <Box className="sale-main-column">
        <Paper className="scanner-panel" elevation={0}>
          <Stack
            component="form"
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.25}
            onSubmit={submitBarcode}
          >
            <TextField
              inputRef={barcodeRef}
              value={barcode}
              onChange={(event) => setBarcode(event.target.value)}
              placeholder={tr(language, 'امسح الباركود ثم Enter', 'Scan barcode, then press Enter')}
              disabled={scan.isPending}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <BarcodeReaderIcon color="primary" />
                    </InputAdornment>
                  ),
                },
              }}
            />
            <Button type="submit" variant="contained" disabled={!barcode.trim() || scan.isPending}>
              {tr(language, 'إضافة', 'Add')}
            </Button>
          </Stack>
          {scan.isPending ? <LinearProgress sx={{ mt: 1 }} /> : null}
          <Stack
            component="form"
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.25}
            sx={{ mt: 1.25 }}
            onSubmit={(event) => {
              event.preventDefault();
              setSearchTerm(searchInput.trim());
            }}
          >
            <TextField
              inputRef={searchRef}
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder={tr(language, 'ابحث بالاسم أو SKU — F4', 'Search by name or SKU — F4')}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchRoundedIcon />
                    </InputAdornment>
                  ),
                },
              }}
            />
            <Button type="submit" variant="outlined" disabled={searchInput.trim().length < 2}>
              {tr(language, 'بحث', 'Search')}
            </Button>
          </Stack>
          {notice ? (
            <Alert
              severity={notice.severity}
              sx={{ mt: 1.25 }}
              onClose={() => setNotice(undefined)}
            >
              {notice.text}
            </Alert>
          ) : null}
        </Paper>

        {searchTerm ? (
          <Paper className="search-results" elevation={0}>
            <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography variant="h6">{tr(language, 'نتائج البحث', 'Search results')}</Typography>
              <IconButton onClick={() => setSearchTerm('')}>
                <CloseRoundedIcon />
              </IconButton>
            </Stack>
            {search.isPending ? (
              <Stack spacing={1}>
                <Skeleton height={64} />
                <Skeleton height={64} />
              </Stack>
            ) : search.isError ? (
              <Alert severity="error">{normalizeApiError(search.error).message}</Alert>
            ) : search.data?.results.length ? (
              <Stack divider={<Divider flexItem />}>
                {search.data.results.map((product) => (
                  <Button
                    key={product.variant_id}
                    className="search-result-row"
                    color="inherit"
                    onClick={() => addSearchProduct(product)}
                  >
                    <Box sx={{ textAlign: 'start' }}>
                      <Typography sx={{ fontWeight: 750 }}>
                        {language === 'ar' ? product.product_name_ar : product.product_name_en}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {language === 'ar' ? product.variant_name_ar : product.variant_name_en} ·{' '}
                        {product.barcode || product.sku}
                      </Typography>
                    </Box>
                    <Box sx={{ textAlign: 'end', marginInlineStart: 'auto' }}>
                      <Typography sx={{ fontWeight: 800 }}>
                        {money(product.unit_price_syp)} ل.س
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {tr(language, 'متاح', 'Available')}: {quantity(product.available_quantity)}
                      </Typography>
                    </Box>
                  </Button>
                ))}
              </Stack>
            ) : (
              <Typography color="text.secondary">
                {tr(language, 'لا توجد منتجات مطابقة.', 'No matching products.')}
              </Typography>
            )}
          </Paper>
        ) : null}

        <Paper className="cart-panel" elevation={0}>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
            <Box>
              <Typography variant="h5">{tr(language, 'فاتورة البيع', 'Current sale')}</Typography>
              <Typography variant="body2" color="text.secondary">
                {cart.length} {tr(language, 'منتج', 'items')}
              </Typography>
            </Box>
            {cart.length ? (
              <Button color="error" onClick={() => setCart([])}>
                {tr(language, 'تفريغ السلة', 'Clear cart')}
              </Button>
            ) : null}
          </Stack>
          <Divider sx={{ my: 1.5 }} />
          {!cart.length ? (
            <Box className="empty-cart">
              <BarcodeReaderIcon />
              <Typography variant="h6">
                {tr(language, 'امسح أول منتج', 'Scan the first item')}
              </Typography>
              <Typography color="text.secondary">
                {tr(
                  language,
                  'يبقى حقل الباركود جاهزًا للقارئ تلقائيًا.',
                  'The barcode field stays ready for the scanner.',
                )}
              </Typography>
            </Box>
          ) : (
            <Stack divider={<Divider flexItem />}>
              {cart.map((item) => (
                <Box key={item.product.variant_id} className="cart-row">
                  <Box className="cart-product-copy">
                    <Typography sx={{ fontWeight: 800 }}>
                      {language === 'ar'
                        ? item.product.product_name_ar
                        : item.product.product_name_en}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {language === 'ar'
                        ? item.product.variant_name_ar
                        : item.product.variant_name_en}{' '}
                      · {item.product.barcode || item.product.sku}
                    </Typography>
                    {item.product.sale_type === 'weight' ? (
                      <Chip
                        size="small"
                        color="warning"
                        label={tr(language, 'أدخل الوزن الفعلي', 'Enter actual weight')}
                        sx={{ mt: 0.75 }}
                      />
                    ) : null}
                  </Box>
                  <Box className="quantity-control">
                    <IconButton
                      size="small"
                      aria-label={tr(language, 'إنقاص الكمية', 'Decrease quantity')}
                      onClick={() =>
                        setCart((items) =>
                          updateQuantity(
                            items,
                            item.product.variant_id,
                            String(Math.max(0.001, Number(item.quantity) - 1)),
                          ),
                        )
                      }
                    >
                      <RemoveRoundedIcon />
                    </IconButton>
                    <TextField
                      value={item.quantity}
                      type="number"
                      onChange={(event) =>
                        setCart((items) =>
                          updateQuantity(items, item.product.variant_id, event.target.value),
                        )
                      }
                      slotProps={{
                        htmlInput: {
                          min: 0.001,
                          max: item.product.available_quantity,
                          step: item.product.sale_type === 'weight' ? 0.001 : 1,
                          'aria-label': tr(language, 'الكمية أو الوزن', 'Quantity or weight'),
                        },
                      }}
                    />
                    <IconButton
                      size="small"
                      aria-label={tr(language, 'زيادة الكمية', 'Increase quantity')}
                      onClick={() =>
                        setCart((items) =>
                          updateQuantity(
                            items,
                            item.product.variant_id,
                            String(Number(item.quantity) + 1),
                          ),
                        )
                      }
                    >
                      <AddRoundedIcon />
                    </IconButton>
                  </Box>
                  <Box className="cart-line-total">
                    <Typography sx={{ fontWeight: 850 }}>
                      {money(Number(item.quantity) * Number(item.product.unit_price_syp))} ل.س
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {money(item.product.unit_price_syp)} × {quantity(item.quantity)}
                    </Typography>
                  </Box>
                  <IconButton
                    color="error"
                    aria-label={tr(language, 'حذف المنتج', 'Remove item')}
                    onClick={() =>
                      setCart((items) => removeProduct(items, item.product.variant_id))
                    }
                  >
                    <DeleteOutlineRoundedIcon />
                  </IconButton>
                </Box>
              ))}
            </Stack>
          )}
        </Paper>
      </Box>

      <Paper component="aside" className="sale-sidebar" elevation={0}>
        <Box>
          <Typography variant="overline" color="text.secondary">
            {tr(language, 'ملخص البيع', 'Sale summary')}
          </Typography>
          <Typography variant="h4" className="sidebar-total">
            {money(localSubtotal(cart))} <small>ل.س</small>
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {tr(
              language,
              'سيعيد الخادم حساب العروض عند الدفع.',
              'Promotions recalculate at payment.',
            )}
          </Typography>
        </Box>
        <Divider />
        <Stack spacing={1}>
          <SummaryRow
            label={tr(language, 'الرصيد الافتتاحي', 'Opening cash')}
            value={shift.opening_cash_syp}
          />
          <SummaryRow
            label={tr(language, 'مبيعات الوردية', 'Shift sales')}
            value={shift.cash_sales_syp}
          />
          <SummaryRow
            label={tr(language, 'مرتجعات الوردية', 'Shift refunds')}
            value={shift.cash_refunds_syp}
          />
          <SummaryRow
            label={tr(language, 'النقد المتوقع', 'Expected cash')}
            value={shift.expected_cash_syp}
            strong
          />
        </Stack>
        <Box className="sidebar-actions">
          <Button
            size="large"
            variant="contained"
            startIcon={<PaymentsRoundedIcon />}
            disabled={!cart.length}
            onClick={() => setPaymentOpen(true)}
          >
            {tr(language, 'الدفع — F2', 'Pay — F2')}
          </Button>
          <Button
            variant="outlined"
            startIcon={<AddCardRoundedIcon />}
            onClick={() => setCashOpen(true)}
          >
            {tr(language, 'حركة صندوق', 'Cash movement')}
          </Button>
          {membership.permission_codes.includes('pos.return') ? (
            <Button
              color="warning"
              variant="outlined"
              startIcon={<AssignmentReturnRoundedIcon />}
              onClick={() => setReturnOpen(true)}
            >
              {tr(language, 'مرتجع', 'Return')}
            </Button>
          ) : null}
          <Button color="error" variant="text" onClick={() => setCloseOpen(true)}>
            {tr(language, 'إغلاق الوردية', 'Close shift')}
          </Button>
        </Box>
      </Paper>

      {paymentOpen ? (
        <PaymentDialog
          language={language}
          organizationId={organizationId}
          shift={shift}
          cart={cart}
          onClose={() => setPaymentOpen(false)}
          onCompleted={(sale) => {
            setPaymentOpen(false);
            setCart([]);
            setReceipt(sale);
            void invalidateShift();
          }}
        />
      ) : null}
      {cashOpen ? (
        <CashMovementDialog
          language={language}
          organizationId={organizationId}
          shift={shift}
          onClose={() => setCashOpen(false)}
          onSaved={() => {
            setCashOpen(false);
            void invalidateShift();
          }}
        />
      ) : null}
      {returnOpen ? (
        <ReturnDialog
          language={language}
          organizationId={organizationId}
          shift={shift}
          onClose={() => setReturnOpen(false)}
          onCompleted={(returnRecord) => {
            setReturnOpen(false);
            setReturnReceipt(returnRecord);
            void invalidateShift();
          }}
        />
      ) : null}
      {closeOpen ? (
        <CloseShiftDialog
          language={language}
          organizationId={organizationId}
          shift={shift}
          canClose={membership.permission_codes.includes('pos.close_shift')}
          onClose={() => setCloseOpen(false)}
          onClosed={() => {
            setCloseOpen(false);
            setCart([]);
            void invalidateShift();
          }}
        />
      ) : null}
      <ReceiptDialog
        language={language}
        sale={receipt}
        organizationName={
          language === 'ar' ? membership.organization.name_ar : membership.organization.name_en
        }
        onClose={() => {
          setReceipt(null);
          focusBarcode();
        }}
      />
      <ReturnReceiptDialog
        language={language}
        returnRecord={returnReceipt}
        organizationName={
          language === 'ar' ? membership.organization.name_ar : membership.organization.name_en
        }
        onClose={() => {
          setReturnReceipt(null);
          focusBarcode();
        }}
      />
    </Box>
  );
}

function PaymentDialog({
  language,
  organizationId,
  shift,
  cart,
  onClose,
  onCompleted,
}: {
  language: POSLanguage;
  organizationId: string;
  shift: POSShift;
  cart: CartItem[];
  onClose: () => void;
  onCompleted: (sale: POSSale) => void;
}) {
  const [amount, setAmount] = useState('');
  const [idempotencyKey] = useState(() => crypto.randomUUID());
  const lines = useMemo(
    () => cart.map((item) => ({ variant_id: item.product.variant_id, quantity: item.quantity })),
    [cart],
  );
  const quote = useQuery({
    queryKey: ['pos', organizationId, 'quote', shift.id, lines],
    queryFn: () => posApi.quoteSale(organizationId, shift.id, lines),
    enabled: lines.length > 0,
    staleTime: 0,
  });
  const suggestedAmount = quote.data ? String(Math.ceil(Number(quote.data.total_syp))) : '';
  const effectiveAmount = amount || suggestedAmount;
  const sale = useMutation({
    mutationFn: () =>
      posApi.createSale(organizationId, {
        shift_id: shift.id,
        idempotency_key: idempotencyKey,
        amount_tendered_syp: effectiveAmount,
        lines,
      }),
    onSuccess: onCompleted,
  });
  const total = Number(quote.data?.total_syp ?? 0);
  const tendered = Number(effectiveAmount || 0);

  return (
    <Dialog open onClose={sale.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{tr(language, 'تحصيل قيمة البيع', 'Collect payment')}</DialogTitle>
      <DialogContent>
        {quote.isPending ? (
          <Stack spacing={1.5}>
            <Skeleton height={80} />
            <Skeleton height={56} />
          </Stack>
        ) : quote.isError ? (
          <Alert severity="error">{normalizeApiError(quote.error).message}</Alert>
        ) : quote.data ? (
          <Stack spacing={2}>
            <Box className="payment-total-card">
              <Typography color="text.secondary">
                {tr(language, 'المطلوب', 'Amount due')}
              </Typography>
              <Typography variant="h3">{money(quote.data.total_syp)} ل.س</Typography>
              {Number(quote.data.discount_syp) > 0 ? (
                <Chip
                  color="success"
                  label={`${tr(language, 'خصم', 'Discount')} ${money(quote.data.discount_syp)} ل.س`}
                />
              ) : null}
            </Box>
            <TextField
              autoFocus
              label={tr(language, 'المبلغ المستلم (ل.س)', 'Cash received (SYP)')}
              value={effectiveAmount}
              type="number"
              onChange={(event) => setAmount(event.target.value)}
              slotProps={{ htmlInput: { min: total, step: 1 } }}
            />
            <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
              <Typography>{tr(language, 'الباقي للزبون', 'Change')}</Typography>
              <Typography variant="h6" color={tendered >= total ? 'success.main' : 'error.main'}>
                {money(Math.max(0, tendered - total))} ل.س
              </Typography>
            </Stack>
            {sale.error ? (
              <Alert severity="error">{normalizeApiError(sale.error).message}</Alert>
            ) : null}
          </Stack>
        ) : null}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={sale.isPending}>
          {tr(language, 'إلغاء', 'Cancel')}
        </Button>
        <Button
          variant="contained"
          size="large"
          disabled={!quote.data || tendered < total || sale.isPending}
          onClick={() => sale.mutate()}
        >
          {sale.isPending
            ? tr(language, 'جارٍ اعتماد البيع…', 'Completing sale…')
            : tr(language, 'اعتماد وطباعة', 'Complete and print')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CashMovementDialog({
  language,
  organizationId,
  shift,
  onClose,
  onSaved,
}: {
  language: POSLanguage;
  organizationId: string;
  shift: POSShift;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [type, setType] = useState<'cash_in' | 'cash_out'>('cash_in');
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const mutation = useMutation({
    mutationFn: () =>
      posApi.recordCashMovement(organizationId, shift.id, {
        movement_type: type,
        amount_syp: amount,
        reason,
      }),
    onSuccess: onSaved,
  });
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="xs">
      <DialogTitle>{tr(language, 'تسجيل حركة صندوق', 'Record cash movement')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 0.5 }}>
          <FormControl fullWidth size="small">
            <InputLabel>{tr(language, 'نوع الحركة', 'Movement type')}</InputLabel>
            <Select
              value={type}
              label={tr(language, 'نوع الحركة', 'Movement type')}
              onChange={(event) => setType(event.target.value)}
            >
              <MenuItem value="cash_in">{tr(language, 'إدخال نقدي', 'Cash in')}</MenuItem>
              <MenuItem value="cash_out">{tr(language, 'إخراج نقدي', 'Cash out')}</MenuItem>
            </Select>
          </FormControl>
          <TextField
            label={tr(language, 'المبلغ (ل.س)', 'Amount (SYP)')}
            type="number"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            slotProps={{ htmlInput: { min: 1, step: 1 } }}
          />
          <TextField
            label={tr(language, 'السبب', 'Reason')}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            multiline
            minRows={2}
          />
          {mutation.error ? (
            <Alert severity="error">{normalizeApiError(mutation.error).message}</Alert>
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{tr(language, 'إلغاء', 'Cancel')}</Button>
        <Button
          variant="contained"
          disabled={!amount || !reason.trim() || mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          {tr(language, 'حفظ الحركة', 'Save movement')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function CloseShiftDialog({
  language,
  organizationId,
  shift,
  canClose,
  onClose,
  onClosed,
}: {
  language: POSLanguage;
  organizationId: string;
  shift: POSShift;
  canClose: boolean;
  onClose: () => void;
  onClosed: () => void;
}) {
  const [actual, setActual] = useState('');
  const [note, setNote] = useState('');
  const effectiveActual = actual || shift.expected_cash_syp;
  const mutation = useMutation({
    mutationFn: () => posApi.closeShift(organizationId, shift.id, effectiveActual, note),
    onSuccess: onClosed,
  });
  const difference = Number(effectiveActual) - Number(shift.expected_cash_syp);
  return (
    <Dialog open onClose={mutation.isPending ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{tr(language, 'إغلاق وردية الكاشير', 'Close POS shift')}</DialogTitle>
      <DialogContent>
        {!canClose ? (
          <Alert severity="warning">
            {tr(language, 'لا تملك صلاحية إغلاق الوردية.', 'You cannot close this shift.')}
          </Alert>
        ) : (
          <Stack spacing={2} sx={{ pt: 0.5 }}>
            <Stack className="shift-close-summary" spacing={1}>
              <SummaryRow
                label={tr(language, 'مبيعات نقدية', 'Cash sales')}
                value={shift.cash_sales_syp}
              />
              <SummaryRow label={tr(language, 'إدخال نقدي', 'Cash in')} value={shift.cash_in_syp} />
              <SummaryRow
                label={tr(language, 'إخراج نقدي', 'Cash out')}
                value={shift.cash_out_syp}
              />
              <Divider />
              <SummaryRow
                label={tr(language, 'المتوقع', 'Expected')}
                value={shift.expected_cash_syp}
                strong
              />
            </Stack>
            <TextField
              autoFocus
              label={tr(language, 'النقد الفعلي بعد العد', 'Actual counted cash')}
              type="number"
              value={effectiveActual}
              onChange={(event) => setActual(event.target.value)}
              slotProps={{ htmlInput: { min: 0, step: 1 } }}
            />
            <Alert severity={difference === 0 ? 'success' : 'warning'}>
              {tr(language, 'فرق الصندوق', 'Drawer difference')}: {money(difference)} ل.س
            </Alert>
            <TextField
              label={tr(language, 'ملاحظة الإغلاق', 'Closing note')}
              value={note}
              onChange={(event) => setNote(event.target.value)}
              multiline
              minRows={2}
            />
            {mutation.error ? (
              <Alert severity="error">{normalizeApiError(mutation.error).message}</Alert>
            ) : null}
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{tr(language, 'إلغاء', 'Cancel')}</Button>
        <Button
          color="error"
          variant="contained"
          disabled={!canClose || !effectiveActual || mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          {tr(language, 'تأكيد إغلاق الوردية', 'Confirm shift close')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function ReceiptDialog({
  language,
  sale,
  organizationName,
  onClose,
}: {
  language: POSLanguage;
  sale: POSSale | null;
  organizationName: string;
  onClose: () => void;
}) {
  return (
    <Dialog open={Boolean(sale)} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle className="no-print">
        {tr(language, 'تم البيع بنجاح', 'Sale completed')}
      </DialogTitle>
      <DialogContent>
        {sale ? (
          <Box id="thermal-receipt" className="thermal-receipt">
            <Typography className="receipt-store">{organizationName}</Typography>
            <Typography>{tr(language, 'فاتورة مبيعات', 'Sales receipt')}</Typography>
            <Divider className="receipt-divider" />
            <ReceiptPair label={tr(language, 'رقم الفاتورة', 'Receipt')} value={sale.sale_number} />
            <ReceiptPair
              label={tr(language, 'التاريخ', 'Date')}
              value={new Intl.DateTimeFormat(language === 'ar' ? 'ar-SY' : 'en-GB', {
                dateStyle: 'short',
                timeStyle: 'short',
              }).format(new Date(sale.completed_at))}
            />
            <ReceiptPair label={tr(language, 'الكاشير', 'Cashier')} value={sale.cashier_name} />
            <Divider className="receipt-divider" />
            <Stack spacing={1}>
              {sale.lines.map((line) => (
                <Box key={line.id}>
                  <Typography sx={{ fontWeight: 800 }}>
                    {language === 'ar' ? line.product_name_ar : line.product_name_en}
                  </Typography>
                  <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
                    <Typography variant="body2">
                      {quantity(line.quantity)} × {money(line.unit_price_syp)}
                    </Typography>
                    <Typography variant="body2" sx={{ fontWeight: 800 }}>
                      {money(line.line_total_syp)}
                    </Typography>
                  </Stack>
                </Box>
              ))}
            </Stack>
            <Divider className="receipt-divider" />
            <ReceiptPair
              label={tr(language, 'المجموع', 'Subtotal')}
              value={`${money(sale.subtotal_syp)} ل.س`}
            />
            {Number(sale.discount_syp) > 0 ? (
              <ReceiptPair
                label={tr(language, 'الخصم', 'Discount')}
                value={`${money(sale.discount_syp)} ل.س`}
              />
            ) : null}
            <ReceiptPair
              label={tr(language, 'الإجمالي', 'Total')}
              value={`${money(sale.total_syp)} ل.س`}
              strong
            />
            <ReceiptPair
              label={tr(language, 'المستلم', 'Cash')}
              value={`${money(sale.amount_tendered_syp)} ل.س`}
            />
            <ReceiptPair
              label={tr(language, 'الباقي', 'Change')}
              value={`${money(sale.change_syp)} ل.س`}
            />
            <Divider className="receipt-divider" />
            <Typography className="receipt-thanks">
              {tr(language, 'شكرًا لتسوقكم معنا', 'Thank you for shopping with us')}
            </Typography>
          </Box>
        ) : null}
      </DialogContent>
      <DialogActions className="no-print">
        <Button onClick={onClose}>{tr(language, 'إغلاق', 'Close')}</Button>
        <Button variant="contained" startIcon={<PrintRoundedIcon />} onClick={() => window.print()}>
          {tr(language, 'طباعة الفاتورة', 'Print receipt')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SummaryRow({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: string;
  strong?: boolean;
}) {
  return (
    <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'baseline' }}>
      <Typography color="text.secondary" sx={{ fontWeight: strong ? 750 : 500 }}>
        {label}
      </Typography>
      <Typography sx={{ fontWeight: strong ? 850 : 700 }}>{money(value)} ل.س</Typography>
    </Stack>
  );
}

function ReceiptPair({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: string;
  strong?: boolean;
}) {
  return (
    <Stack direction="row" sx={{ justifyContent: 'space-between' }}>
      <Typography sx={{ fontWeight: strong ? 900 : 500 }}>{label}</Typography>
      <Typography sx={{ fontWeight: strong ? 900 : 650 }}>{value}</Typography>
    </Stack>
  );
}

function money(value: number | string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return '0';
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(number);
}

function quantity(value: number | string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return '0';
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 }).format(number);
}
