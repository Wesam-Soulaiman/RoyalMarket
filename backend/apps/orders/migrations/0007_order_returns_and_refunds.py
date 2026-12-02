import uuid

import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_customerprofile_employeeprofile"),
        ("catalog", "0004_productimage"),
        ("orders", "0006_alter_invoiceline_barcode_alter_invoiceline_sku"),
        ("organizations", "0002_alter_branch_organization_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="OrderReturnSequence",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("next_number", models.PositiveBigIntegerField(default=1)),
                (
                    "organization",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="order_return_sequence",
                        to="organizations.organization",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("next_number__gte", 1)),
                        name="orders_return_seq_positive",
                    )
                ]
            },
        ),
        migrations.CreateModel(
            name="OrderReturn",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("return_number", models.CharField(max_length=32)),
                ("reason", models.CharField(max_length=500)),
                ("notes", models.TextField(blank=True)),
                ("refund_delivery_fee", models.BooleanField(default=False)),
                ("product_refund_syp", models.DecimalField(decimal_places=2, max_digits=18)),
                (
                    "delivery_refund_syp",
                    models.DecimalField(decimal_places=2, default=0, max_digits=18),
                ),
                ("total_refund_syp", models.DecimalField(decimal_places=2, max_digits=18)),
                ("processed_at", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "invoice",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="returns",
                        to="orders.invoice",
                    ),
                ),
                (
                    "order",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="returns",
                        to="orders.order",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="order_returns",
                        to="organizations.organization",
                    ),
                ),
                (
                    "processed_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="processed_order_returns",
                        to="accounts.employeeprofile",
                    ),
                ),
            ],
            options={
                "ordering": ("-processed_at", "-id"),
                "indexes": [
                    models.Index(
                        fields=["organization", "-processed_at", "id"],
                        name="orders_return_list_idx",
                    ),
                    models.Index(
                        fields=["organization", "order", "-processed_at", "id"],
                        name="orders_return_order_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("organization", "return_number"),
                        name="orders_return_org_number_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("product_refund_syp__gte", 0),
                            ("delivery_refund_syp__gte", 0),
                            ("total_refund_syp__gte", 0),
                        ),
                        name="orders_return_amounts_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            total_refund_syp=models.F("product_refund_syp")
                            + models.F("delivery_refund_syp")
                        ),
                        name="orders_return_total_equation",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(("reason", ""))
                        & models.Q(("reason", django.db.models.functions.text.Trim("reason"))),
                        name="orders_return_reason_canon",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="OrderReturnLine",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("quantity", models.DecimalField(decimal_places=3, max_digits=18)),
                (
                    "condition",
                    models.CharField(
                        choices=[("saleable", "Saleable"), ("damaged", "Damaged")],
                        max_length=16,
                    ),
                ),
                ("unit_refund_syp", models.DecimalField(decimal_places=2, max_digits=18)),
                ("refund_amount_syp", models.DecimalField(decimal_places=2, max_digits=18)),
                ("product_name_ar", models.CharField(max_length=180)),
                ("product_name_en", models.CharField(max_length=180)),
                ("variant_name_ar", models.CharField(max_length=180)),
                ("variant_name_en", models.CharField(max_length=180)),
                ("sku", models.CharField(blank=True, max_length=80)),
                ("barcode", models.CharField(blank=True, max_length=80)),
                (
                    "unit",
                    models.CharField(
                        choices=[
                            ("piece", "Piece"),
                            ("box", "Box"),
                            ("kilogram", "Kilogram"),
                            ("gram", "Gram"),
                            ("liter", "Liter"),
                        ],
                        max_length=16,
                    ),
                ),
                ("unit_value", models.DecimalField(decimal_places=3, max_digits=18)),
                ("sort_order", models.PositiveIntegerField(default=0)),
                (
                    "invoice_line",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="return_lines",
                        to="orders.invoiceline",
                    ),
                ),
                (
                    "order_return",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="lines",
                        to="orders.orderreturn",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="order_return_lines",
                        to="organizations.organization",
                    ),
                ),
                (
                    "variant",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="order_return_lines",
                        to="catalog.productvariant",
                    ),
                ),
            ],
            options={
                "ordering": ("order_return_id", "sort_order", "id"),
                "indexes": [
                    models.Index(
                        fields=["organization", "order_return", "sort_order", "id"],
                        name="orders_ret_line_return_idx",
                    ),
                    models.Index(
                        fields=["organization", "invoice_line", "id"],
                        name="orders_ret_line_invoice_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("order_return", "invoice_line"),
                        name="orders_ret_line_invoice_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("quantity__gt", 0),
                            ("unit_refund_syp__gte", 0),
                            ("refund_amount_syp__gte", 0),
                        ),
                        name="orders_ret_line_values_valid",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Refund",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("amount_syp", models.DecimalField(decimal_places=2, max_digits=18)),
                (
                    "method",
                    models.CharField(choices=[("cash", "Cash")], default="cash", max_length=16),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[("completed", "Completed")],
                        default="completed",
                        max_length=16,
                    ),
                ),
                ("notes", models.CharField(blank=True, max_length=500)),
                ("processed_at", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "invoice",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="refunds",
                        to="orders.invoice",
                    ),
                ),
                (
                    "order_return",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="refund",
                        to="orders.orderreturn",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="refunds",
                        to="organizations.organization",
                    ),
                ),
                (
                    "processed_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="processed_refunds",
                        to="accounts.employeeprofile",
                    ),
                ),
            ],
            options={
                "ordering": ("-processed_at", "-id"),
                "indexes": [
                    models.Index(
                        fields=["organization", "invoice", "-processed_at", "id"],
                        name="orders_refund_invoice_idx",
                    )
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("amount_syp__gte", 0)),
                        name="orders_refund_amount_valid",
                    )
                ],
            },
        ),
    ]
