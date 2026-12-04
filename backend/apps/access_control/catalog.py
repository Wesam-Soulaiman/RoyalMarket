from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PermissionSpec:
    code: str
    name_ar: str
    name_en: str


PERMISSION_CATALOG = (
    PermissionSpec("roles.view", "عرض الأدوار والصلاحيات", "View roles and permissions"),
    PermissionSpec("roles.manage", "إدارة الأدوار والصلاحيات", "Manage roles and permissions"),
    PermissionSpec("employees.view", "عرض الموظفين", "View employees"),
    PermissionSpec("employees.manage", "إدارة الموظفين", "Manage employees"),
    PermissionSpec("employees.assign_roles", "إسناد أدوار الموظفين", "Assign employee roles"),
    PermissionSpec("catalog.view", "عرض الأقسام والعلامات التجارية", "View categories and brands"),
    PermissionSpec(
        "catalog.manage", "إدارة الأقسام والعلامات التجارية", "Manage categories and brands"
    ),
    PermissionSpec("products.view", "عرض المنتجات", "View products"),
    PermissionSpec("products.create", "إنشاء المنتجات", "Create products"),
    PermissionSpec("products.update", "تعديل المنتجات", "Update products"),
    PermissionSpec("products.archive", "أرشفة المنتجات", "Archive products"),
    PermissionSpec("products.change_price", "تغيير أسعار المنتجات", "Change product prices"),
    PermissionSpec("products.import", "استيراد المنتجات", "Import products"),
    PermissionSpec("products.bulk_update", "تعديل المنتجات جماعيًا", "Bulk update products"),
    PermissionSpec("inventory.view", "عرض المخزون", "View inventory"),
    PermissionSpec("inventory.adjust", "تسوية المخزون", "Adjust inventory"),
    PermissionSpec("inventory.count", "تنفيذ الجرد", "Perform inventory counts"),
    PermissionSpec("inventory.view_expiry", "عرض الصلاحيات والتنبيهات", "View expiry alerts"),
    PermissionSpec("suppliers.view", "عرض الموردين", "View suppliers"),
    PermissionSpec("suppliers.manage", "إدارة الموردين", "Manage suppliers"),
    PermissionSpec("purchases.view", "عرض فواتير الشراء", "View purchase invoices"),
    PermissionSpec("purchases.create", "إنشاء فواتير الشراء", "Create purchase invoices"),
    PermissionSpec("purchases.update", "تعديل فواتير الشراء", "Update purchase invoices"),
    PermissionSpec("purchases.receive", "استلام المشتريات", "Receive purchases"),
    PermissionSpec("purchases.cancel", "إلغاء فواتير الشراء", "Cancel purchase invoices"),
    PermissionSpec("orders.view", "عرض الطلبات", "View orders"),
    PermissionSpec("orders.accept", "قبول الطلبات", "Accept orders"),
    PermissionSpec("orders.reject", "رفض الطلبات", "Reject orders"),
    PermissionSpec("orders.prepare", "تجهيز الطلبات", "Prepare orders"),
    PermissionSpec("orders.edit", "تعديل الطلبات", "Edit orders"),
    PermissionSpec("orders.assign_delivery", "إسناد التوصيل", "Assign deliveries"),
    PermissionSpec("orders.cancel", "إلغاء الطلبات", "Cancel orders"),
    PermissionSpec("orders.refund", "استرجاع الطلبات", "Refund orders"),
    PermissionSpec("delivery.view_assigned", "عرض التوصيلات المسندة", "View assigned deliveries"),
    PermissionSpec("delivery.update_status", "تحديث حالة التوصيل", "Update delivery status"),
    PermissionSpec("delivery.collect", "تسجيل المبالغ المحصلة", "Record collected payments"),
    PermissionSpec("customers.view", "عرض العملاء", "View customers"),
    PermissionSpec("customers.contact", "التواصل مع العملاء", "Contact customers"),
    PermissionSpec("promotions.manage", "إدارة العروض والكوبونات", "Manage promotions and coupons"),
    PermissionSpec("reports.view_sales", "عرض تقارير المبيعات", "View sales reports"),
    PermissionSpec("reports.view_profit", "عرض تقارير الأرباح", "View profit reports"),
    PermissionSpec("audit.view", "عرض سجل النشاط", "View audit log"),
    PermissionSpec("pos.view", "عرض إدارة الكاشير", "View POS administration"),
    PermissionSpec(
        "pos.manage_registers",
        "إدارة نقاط الكاشير",
        "Manage POS registers",
    ),
    PermissionSpec("pos.open_shift", "فتح وردية الكاشير", "Open POS shifts"),
    PermissionSpec("pos.close_shift", "إغلاق وردية الكاشير", "Close POS shifts"),
    PermissionSpec("pos.sell", "تنفيذ مبيعات الكاشير", "Process POS sales"),
    PermissionSpec("pos.return", "تنفيذ مرتجعات الكاشير", "Process POS returns"),
)

PERMISSION_CODES = frozenset(spec.code for spec in PERMISSION_CATALOG)
