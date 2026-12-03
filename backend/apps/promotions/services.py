from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import CustomerProfile, EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import Category, Product, ProductVariant
from apps.orders.models import Order, OrderLine
from apps.organizations.models import Organization
from apps.promotions.cache import active_promotion_ids, invalidate_promotions_cache
from apps.promotions.models import (
    Coupon,
    CouponRedemption,
    CouponTarget,
    DiscountScope,
    DiscountType,
    OrderDiscount,
    OrderLineDiscount,
    Promotion,
    PromotionTarget,
)

MONEY_STEP = Decimal("0.01")
ZERO_MONEY = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class PricingLineInput:
    variant: ProductVariant
    quantity: Decimal
    unit_price_syp: Decimal
    gross_syp: Decimal


@dataclass(frozen=True, slots=True)
class DiscountApplication:
    source: str
    source_id: UUID | None
    name_ar: str
    name_en: str
    code: str
    discount_type: str
    amount_syp: Decimal
    allocations: dict[UUID, Decimal]
    rule_snapshot: dict[str, Any]


@dataclass(frozen=True, slots=True)
class CheckoutLinePricing:
    variant_id: UUID
    quantity: Decimal
    unit_price_syp: Decimal
    gross_syp: Decimal
    discount_syp: Decimal
    net_syp: Decimal


@dataclass(frozen=True, slots=True)
class CheckoutPricing:
    subtotal_syp: Decimal
    discount_syp: Decimal
    net_products_syp: Decimal
    lines: tuple[CheckoutLinePricing, ...]
    applications: tuple[DiscountApplication, ...]
    coupon_code: str


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_STEP, rounding=ROUND_HALF_UP)


def _validate_actor(organization: Organization, employee: EmployeeProfile) -> None:
    if employee.organization_id != organization.id or not employee.is_active:
        raise ValidationError({"performed_by": "The employee is unavailable for this store."})


def _rule_snapshot(rule: Promotion | Coupon) -> dict[str, Any]:
    return {
        "discount_type": rule.discount_type,
        "scope": rule.scope,
        "value": str(rule.value),
        "minimum_order_syp": (
            str(rule.minimum_order_syp) if rule.minimum_order_syp is not None else None
        ),
        "maximum_discount_syp": (
            str(rule.maximum_discount_syp) if rule.maximum_discount_syp is not None else None
        ),
        "buy_quantity": getattr(rule, "buy_quantity", None),
        "get_quantity": getattr(rule, "get_quantity", None),
    }


def _category_descendants(organization_id: UUID, roots: set[UUID]) -> set[UUID]:
    if not roots:
        return set()
    rows = list(
        Category.objects.filter(organization_id=organization_id).values_list("id", "parent_id")
    )
    children: dict[UUID | None, list[UUID]] = {}
    for category_id, parent_id in rows:
        children.setdefault(parent_id, []).append(category_id)
    result = set(roots)
    pending = list(roots)
    while pending:
        current = pending.pop()
        for child_id in children.get(current, []):
            if child_id not in result:
                result.add(child_id)
                pending.append(child_id)
    return result


def _eligible_lines(
    rule: Promotion | Coupon,
    lines: tuple[PricingLineInput, ...],
) -> tuple[PricingLineInput, ...]:
    if rule.scope == DiscountScope.ORDER:
        return lines
    targets = cast(list[PromotionTarget | CouponTarget], list(rule.targets.all()))
    if rule.scope == DiscountScope.VARIANT:
        target_ids = {target.variant_id for target in targets if target.variant_id is not None}
        return tuple(line for line in lines if line.variant.id in target_ids)
    if rule.scope == DiscountScope.PRODUCT:
        target_ids = {target.product_id for target in targets if target.product_id is not None}
        return tuple(line for line in lines if line.variant.product_id in target_ids)
    root_ids = {target.category_id for target in targets if target.category_id is not None}
    target_ids = _category_descendants(rule.organization_id, root_ids)
    return tuple(line for line in lines if line.variant.product.category_id in target_ids)


def _allocate_proportionally(
    amount: Decimal,
    weights: dict[UUID, Decimal],
) -> dict[UUID, Decimal]:
    positive = [(key, value) for key, value in weights.items() if value > 0]
    if amount <= 0 or not positive:
        return {}
    total_weight = sum((value for _key, value in positive), ZERO_MONEY)
    remaining = _money(min(amount, total_weight))
    allocations: dict[UUID, Decimal] = {}
    for index, (key, weight) in enumerate(positive):
        if index == len(positive) - 1:
            allocated = remaining
        else:
            allocated = _money(amount * weight / total_weight)
            allocated = min(allocated, weight, remaining)
        if allocated > 0:
            allocations[key] = allocated
            remaining -= allocated
    return allocations


def _cap_allocations(
    allocations: dict[UUID, Decimal],
    maximum: Decimal | None,
) -> dict[UUID, Decimal]:
    total = sum(allocations.values(), ZERO_MONEY)
    if maximum is None or total <= maximum:
        return allocations
    return _allocate_proportionally(maximum, allocations)


def _rule_allocations(
    rule: Promotion | Coupon,
    lines: tuple[PricingLineInput, ...],
    *,
    order_subtotal: Decimal,
) -> dict[UUID, Decimal]:
    if rule.minimum_order_syp is not None and order_subtotal < rule.minimum_order_syp:
        return {}
    eligible = _eligible_lines(rule, lines)
    if not eligible:
        return {}
    allocations: dict[UUID, Decimal]
    if rule.discount_type == DiscountType.PERCENTAGE:
        allocations = {
            line.variant.id: min(
                line.gross_syp,
                _money(line.gross_syp * rule.value / Decimal("100")),
            )
            for line in eligible
        }
    elif rule.discount_type == DiscountType.FIXED_AMOUNT:
        allocations = _allocate_proportionally(
            rule.value,
            {line.variant.id: line.gross_syp for line in eligible},
        )
    else:
        buy_quantity = int(getattr(rule, "buy_quantity", 0) or 0)
        get_quantity = int(getattr(rule, "get_quantity", 0) or 0)
        bundle = buy_quantity + get_quantity
        allocations = {}
        if bundle > 0:
            for line in eligible:
                if line.variant.sale_type != ProductVariant.SaleType.UNIT:
                    continue
                complete_bundles = int(
                    (line.quantity / Decimal(bundle)).to_integral_value(rounding=ROUND_DOWN)
                )
                free_quantity = Decimal(complete_bundles * get_quantity)
                discount = min(line.gross_syp, _money(free_quantity * line.unit_price_syp))
                if discount > 0:
                    allocations[line.variant.id] = discount
    return _cap_allocations(allocations, rule.maximum_discount_syp)


def _application(
    rule: Promotion | Coupon,
    source: str,
    allocations: dict[UUID, Decimal],
) -> DiscountApplication | None:
    amount = sum(allocations.values(), ZERO_MONEY)
    if amount <= 0:
        return None
    return DiscountApplication(
        source=source,
        source_id=rule.id,
        name_ar=rule.name_ar,
        name_en=rule.name_en,
        code=rule.code if isinstance(rule, Coupon) else "",
        discount_type=rule.discount_type,
        amount_syp=_money(amount),
        allocations=allocations,
        rule_snapshot=_rule_snapshot(rule),
    )


def _active_promotions(organization: Organization) -> tuple[Promotion, ...]:
    now = timezone.now()
    ids = active_promotion_ids(organization.id)
    if not ids:
        return ()
    return tuple(
        Promotion.objects.filter(
            id__in=ids,
            organization=organization,
            is_active=True,
            starts_at__lte=now,
            ends_at__gt=now,
        )
        .prefetch_related("targets")
        .order_by("priority", "id")
    )


def _coupon(
    organization: Organization,
    customer: CustomerProfile,
    code: str,
    *,
    lock: bool,
) -> Coupon:
    normalized = code.strip().upper()
    queryset = Coupon.objects.filter(organization=organization, code=normalized).prefetch_related(
        "targets"
    )
    if lock:
        queryset = queryset.select_for_update()
    coupon = queryset.first()
    if coupon is None:
        raise ValidationError({"coupon_code": "The coupon code is invalid."})
    now = timezone.now()
    if not coupon.is_active or coupon.starts_at > now or coupon.ends_at <= now:
        raise ValidationError({"coupon_code": "The coupon is inactive or expired."})
    active_redemptions = CouponRedemption.objects.filter(coupon=coupon, is_active=True)
    if (
        coupon.usage_limit_total is not None
        and active_redemptions.count() >= coupon.usage_limit_total
    ):
        raise ValidationError({"coupon_code": "The coupon usage limit has been reached."})
    if active_redemptions.filter(customer=customer).count() >= coupon.usage_limit_per_customer:
        raise ValidationError({"coupon_code": "You have already used this coupon."})
    return coupon


def calculate_checkout_pricing(
    *,
    organization: Organization,
    customer: CustomerProfile | None,
    lines: Iterable[PricingLineInput],
    coupon_code: str = "",
    manual_discount_syp: Decimal = ZERO_MONEY,
    lock_coupon: bool = False,
) -> CheckoutPricing:
    prepared = tuple(lines)
    subtotal = _money(sum((line.gross_syp for line in prepared), ZERO_MONEY))
    if subtotal <= 0:
        raise ValidationError({"lines": "At least one priced line is required."})
    normalized_manual = _money(manual_discount_syp)
    if normalized_manual < 0 or normalized_manual > subtotal:
        raise ValidationError({"discount_syp": "The manual discount is invalid."})
    if normalized_manual > 0 and coupon_code.strip():
        raise ValidationError(
            {"coupon_code": "A coupon cannot be combined with a manual discount."}
        )

    applications: list[DiscountApplication] = []
    if normalized_manual > 0:
        applications.append(
            DiscountApplication(
                source=OrderDiscount.Source.MANUAL,
                source_id=None,
                name_ar="خصم يدوي",
                name_en="Manual discount",
                code="",
                discount_type=DiscountType.FIXED_AMOUNT,
                amount_syp=normalized_manual,
                allocations=_allocate_proportionally(
                    normalized_manual,
                    {line.variant.id: line.gross_syp for line in prepared},
                ),
                rule_snapshot={
                    "discount_type": DiscountType.FIXED_AMOUNT,
                    "scope": DiscountScope.ORDER,
                    "value": str(normalized_manual),
                },
            )
        )
    else:
        promotion_candidates: list[tuple[Promotion, DiscountApplication]] = []
        for promotion in _active_promotions(organization):
            candidate = _application(
                promotion,
                OrderDiscount.Source.PROMOTION,
                _rule_allocations(promotion, prepared, order_subtotal=subtotal),
            )
            if candidate is not None:
                promotion_candidates.append((promotion, candidate))
        best_promotion: tuple[Promotion, DiscountApplication] | None = None
        if promotion_candidates:
            best_promotion = max(
                promotion_candidates,
                key=lambda item: (item[1].amount_syp, -item[0].priority),
            )

        if coupon_code.strip():
            if customer is None:
                raise ValidationError(
                    {"coupon_code": "A customer account is required to use a coupon."}
                )
            coupon = _coupon(
                organization,
                customer,
                coupon_code,
                lock=lock_coupon,
            )
            promotion_for_stack = (
                best_promotion
                if best_promotion is not None
                and coupon.is_combinable_with_promotions
                and best_promotion[0].is_combinable_with_coupon
                else None
            )
            if promotion_for_stack is not None:
                applications.append(promotion_for_stack[1])
                promotion_allocations = promotion_for_stack[1].allocations
                coupon_lines = tuple(
                    PricingLineInput(
                        variant=line.variant,
                        quantity=line.quantity,
                        unit_price_syp=line.unit_price_syp,
                        gross_syp=max(
                            ZERO_MONEY,
                            line.gross_syp - promotion_allocations.get(line.variant.id, ZERO_MONEY),
                        ),
                    )
                    for line in prepared
                )
            else:
                coupon_lines = prepared
            coupon_application = _application(
                coupon,
                OrderDiscount.Source.COUPON,
                _rule_allocations(coupon, coupon_lines, order_subtotal=subtotal),
            )
            if coupon_application is None:
                raise ValidationError({"coupon_code": "The coupon does not apply to this cart."})
            applications.append(coupon_application)
        elif best_promotion is not None:
            applications.append(best_promotion[1])

    line_discounts: dict[UUID, Decimal] = {}
    for application in applications:
        for variant_id, amount in application.allocations.items():
            line_discounts[variant_id] = line_discounts.get(variant_id, ZERO_MONEY) + amount
    priced_lines = tuple(
        CheckoutLinePricing(
            variant_id=line.variant.id,
            quantity=line.quantity,
            unit_price_syp=line.unit_price_syp,
            gross_syp=line.gross_syp,
            discount_syp=min(line.gross_syp, line_discounts.get(line.variant.id, ZERO_MONEY)),
            net_syp=max(
                ZERO_MONEY,
                line.gross_syp - line_discounts.get(line.variant.id, ZERO_MONEY),
            ),
        )
        for line in prepared
    )
    total_discount = _money(sum((line.discount_syp for line in priced_lines), ZERO_MONEY))
    return CheckoutPricing(
        subtotal_syp=subtotal,
        discount_syp=total_discount,
        net_products_syp=subtotal - total_discount,
        lines=priced_lines,
        applications=tuple(applications),
        coupon_code=coupon_code.strip().upper(),
    )


def build_storefront_promotion_map(
    organization: Organization,
    variants: Iterable[ProductVariant],
) -> dict[UUID, dict[str, Any]]:
    """Return safe card badges without presenting a cart-dependent price as final."""
    prepared_variants = tuple(variants)
    if not prepared_variants:
        return {}
    dummy_lines = tuple(
        PricingLineInput(
            variant=variant,
            quantity=Decimal("1.000"),
            unit_price_syp=Decimal("1.00"),
            gross_syp=Decimal("1.00"),
        )
        for variant in prepared_variants
    )
    result: dict[UUID, dict[str, Any]] = {}
    rank: dict[UUID, tuple[int, Decimal, int]] = {}
    for promotion in _active_promotions(organization):
        if promotion.scope == DiscountScope.ORDER or promotion.minimum_order_syp not in {
            None,
            ZERO_MONEY,
        }:
            continue
        if promotion.discount_type not in {
            DiscountType.PERCENTAGE,
            DiscountType.BUY_X_GET_Y,
        }:
            continue
        eligible = _eligible_lines(promotion, dummy_lines)
        for line in eligible:
            candidate_rank = (
                1 if promotion.discount_type == DiscountType.PERCENTAGE else 0,
                promotion.value,
                -promotion.priority,
            )
            if candidate_rank <= rank.get(line.variant.id, (-1, ZERO_MONEY, 0)):
                continue
            rank[line.variant.id] = candidate_rank
            result[line.variant.id] = {
                "id": promotion.id,
                "name_ar": promotion.name_ar,
                "name_en": promotion.name_en,
                "discount_type": promotion.discount_type,
                "value": promotion.value,
                "buy_quantity": promotion.buy_quantity,
                "get_quantity": promotion.get_quantity,
                "ends_at": promotion.ends_at,
            }
    return result


def storefront_promoted_product_ids(organization: Organization) -> set[UUID]:
    """Return products targeted by currently active automatic promotions."""
    category_ids: set[UUID] = set()
    product_ids: set[UUID] = set()
    variant_ids: set[UUID] = set()
    for promotion in _active_promotions(organization):
        if promotion.scope == DiscountScope.ORDER:
            continue
        for target in promotion.targets.all():
            if target.category_id is not None:
                category_ids.add(target.category_id)
            elif target.product_id is not None:
                product_ids.add(target.product_id)
            elif target.variant_id is not None:
                variant_ids.add(target.variant_id)

    if category_ids:
        descendant_ids = _category_descendants(organization.id, category_ids)
        product_ids.update(
            Product.objects.filter(
                organization=organization,
                category_id__in=descendant_ids,
            ).values_list("id", flat=True)
        )
    if variant_ids:
        product_ids.update(
            ProductVariant.objects.filter(
                organization=organization,
                id__in=variant_ids,
            ).values_list("product_id", flat=True)
        )
    return product_ids


def persist_order_discounts(
    *,
    order: Order,
    pricing: CheckoutPricing,
    order_lines: dict[UUID, OrderLine],
    customer: CustomerProfile,
) -> None:
    for application in pricing.applications:
        promotion = None
        coupon = None
        if application.source == OrderDiscount.Source.PROMOTION and application.source_id:
            promotion = Promotion.objects.get(
                id=application.source_id, organization=order.organization
            )
        elif application.source == OrderDiscount.Source.COUPON and application.source_id:
            coupon = Coupon.objects.select_for_update().get(
                id=application.source_id,
                organization=order.organization,
            )
        discount = OrderDiscount(
            organization=order.organization,
            order=order,
            source=application.source,
            promotion=promotion,
            coupon=coupon,
            source_name_ar=application.name_ar,
            source_name_en=application.name_en,
            code=application.code,
            discount_type=application.discount_type,
            amount_syp=application.amount_syp,
            rule_snapshot=application.rule_snapshot,
        )
        discount.full_clean()
        discount.save(force_insert=True)
        for variant_id, amount in application.allocations.items():
            if amount <= 0:
                continue
            allocation = OrderLineDiscount(
                organization=order.organization,
                order_discount=discount,
                order_line=order_lines[variant_id],
                amount_syp=amount,
            )
            allocation.full_clean()
            allocation.save(force_insert=True)
        if coupon is not None:
            redemption = CouponRedemption(
                organization=order.organization,
                coupon=coupon,
                customer=customer,
                order=order,
                order_discount=discount,
                code=coupon.code,
                discount_syp=application.amount_syp,
            )
            redemption.full_clean()
            redemption.save(force_insert=True)


def finalize_order_discounts(
    order: Order,
    lines: Iterable[OrderLine],
) -> dict[UUID, Decimal]:
    line_list = list(lines)
    line_by_id = {line.id: line for line in line_list}
    remaining_by_line = {
        line.id: max(ZERO_MONEY, line.final_line_total_syp or ZERO_MONEY) for line in line_list
    }
    result = {line.id: ZERO_MONEY for line in line_list}
    discounts = list(
        OrderDiscount.objects.select_for_update()
        .filter(order=order)
        .prefetch_related("line_allocations")
        .order_by("created_at", "id")
    )
    for discount in discounts:
        final_total = ZERO_MONEY
        snapshot = discount.rule_snapshot
        for allocation in discount.line_allocations.all():
            line = line_by_id.get(allocation.order_line_id)
            if line is None:
                continue
            final_gross = line.final_line_total_syp or ZERO_MONEY
            if final_gross <= 0:
                candidate = ZERO_MONEY
            elif discount.discount_type == DiscountType.BUY_X_GET_Y:
                buy_quantity = int(snapshot.get("buy_quantity") or 0)
                get_quantity = int(snapshot.get("get_quantity") or 0)
                bundle = buy_quantity + get_quantity
                quantity = line.fulfilled_quantity or Decimal("0.000")
                complete = (
                    int((quantity / Decimal(bundle)).to_integral_value(rounding=ROUND_DOWN))
                    if bundle > 0
                    else 0
                )
                candidate = _money(Decimal(complete * get_quantity) * line.unit_price_syp)
            else:
                ratio = min(Decimal("1"), final_gross / line.line_total_syp)
                candidate = _money(allocation.amount_syp * ratio)
            candidate = min(candidate, remaining_by_line[line.id])
            allocation.final_amount_syp = candidate
            allocation.full_clean()
            allocation.save(update_fields=("final_amount_syp", "updated_at"))
            result[line.id] += candidate
            remaining_by_line[line.id] -= candidate
            final_total += candidate
        discount.final_amount_syp = _money(final_total)
        discount.full_clean()
        discount.save(update_fields=("final_amount_syp", "updated_at"))
    return result


def release_coupon_redemption(order: Order) -> None:
    CouponRedemption.objects.select_for_update().filter(order=order, is_active=True).update(
        is_active=False,
        updated_at=timezone.now(),
    )


def _target_objects(
    organization: Organization,
    scope: str,
    target_ids: Iterable[UUID],
) -> list[Category | Product | ProductVariant]:
    unique_ids = set(target_ids)
    if scope == DiscountScope.ORDER:
        if unique_ids:
            raise ValidationError({"target_ids": "Order-wide discounts cannot have targets."})
        return []
    if scope == DiscountScope.CATEGORY:
        objects: list[Category | Product | ProductVariant] = list(
            Category.objects.filter(organization=organization, id__in=unique_ids)
        )
    elif scope == DiscountScope.PRODUCT:
        objects = list(Product.objects.filter(organization=organization, id__in=unique_ids))
    elif scope == DiscountScope.VARIANT:
        objects = list(ProductVariant.objects.filter(organization=organization, id__in=unique_ids))
    else:
        raise ValidationError({"scope": "Unknown discount scope."})
    if len(objects) != len(unique_ids) or not objects:
        raise ValidationError({"target_ids": "Select valid targets from this store."})
    return objects


def _replace_targets(
    rule: Promotion | Coupon,
    targets: list[Category | Product | ProductVariant],
) -> None:
    rule.targets.all().delete()
    target_model = PromotionTarget if isinstance(rule, Promotion) else CouponTarget
    rule_field = "promotion" if isinstance(rule, Promotion) else "coupon"
    for target in targets:
        values: dict[str, Any] = {
            "organization": rule.organization,
            rule_field: rule,
            "category": target if isinstance(target, Category) else None,
            "product": target if isinstance(target, Product) else None,
            "variant": target if isinstance(target, ProductVariant) else None,
        }
        instance = target_model(**values)
        instance.full_clean()
        instance.save(force_insert=True)


@transaction.atomic
def save_promotion(
    *,
    organization: Organization,
    performed_by: EmployeeProfile,
    target_ids: Iterable[UUID],
    promotion: Promotion | None = None,
    audit_context: AuditContext | None = None,
    **values: Any,
) -> Promotion:
    _validate_actor(organization, performed_by)
    locked_organization = Organization.objects.select_for_update().get(id=organization.id)
    if promotion is None:
        instance = Promotion(organization=locked_organization, created_by=performed_by)
        action = "promotions.promotion.created"
        old_values = None
    else:
        instance = Promotion.objects.select_for_update().get(
            id=promotion.id,
            organization=locked_organization,
        )
        action = "promotions.promotion.updated"
        old_values = {
            "name_ar": instance.name_ar,
            "discount_type": instance.discount_type,
            "scope": instance.scope,
            "value": instance.value,
            "is_active": instance.is_active,
        }
    for field, value in values.items():
        setattr(instance, field, value)
    targets = _target_objects(locked_organization, instance.scope, target_ids)
    instance.full_clean()
    instance.save()
    _replace_targets(instance, targets)
    transaction.on_commit(lambda: invalidate_promotions_cache(locked_organization.id))
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=action,
        resource_type="promotions.promotion",
        resource_id=instance.id,
        old_values=old_values,
        new_values={
            "name_ar": instance.name_ar,
            "discount_type": instance.discount_type,
            "scope": instance.scope,
            "value": instance.value,
            "is_active": instance.is_active,
            "target_ids": [target.id for target in targets],
        },
        context=audit_context,
    )
    return instance


@transaction.atomic
def save_coupon(
    *,
    organization: Organization,
    performed_by: EmployeeProfile,
    target_ids: Iterable[UUID],
    coupon: Coupon | None = None,
    audit_context: AuditContext | None = None,
    **values: Any,
) -> Coupon:
    _validate_actor(organization, performed_by)
    locked_organization = Organization.objects.select_for_update().get(id=organization.id)
    if coupon is None:
        instance = Coupon(organization=locked_organization, created_by=performed_by)
        action = "promotions.coupon.created"
        old_values = None
    else:
        instance = Coupon.objects.select_for_update().get(
            id=coupon.id,
            organization=locked_organization,
        )
        action = "promotions.coupon.updated"
        old_values = {
            "code": instance.code,
            "discount_type": instance.discount_type,
            "scope": instance.scope,
            "value": instance.value,
            "is_active": instance.is_active,
        }
    for field, value in values.items():
        setattr(instance, field, value)
    targets = _target_objects(locked_organization, instance.scope, target_ids)
    instance.full_clean()
    instance.save()
    _replace_targets(instance, targets)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=action,
        resource_type="promotions.coupon",
        resource_id=instance.id,
        old_values=old_values,
        new_values={
            "code": instance.code,
            "discount_type": instance.discount_type,
            "scope": instance.scope,
            "value": instance.value,
            "is_active": instance.is_active,
            "target_ids": [target.id for target in targets],
        },
        context=audit_context,
    )
    return instance


def promotion_usage_counts(organization: Organization) -> dict[str, int]:
    values = (
        OrderDiscount.objects.filter(organization=organization)
        .exclude(order__status__in=(Order.Status.REJECTED, Order.Status.CANCELLED))
        .aggregate(
            promotion_uses=Count("id", filter=Q(source=OrderDiscount.Source.PROMOTION)),
            coupon_uses=Count("id", filter=Q(source=OrderDiscount.Source.COUPON)),
        )
    )
    return {key: int(value or 0) for key, value in values.items()}
