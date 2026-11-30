from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0005_remove_invoiceline_orders_invoice_line_idx_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="invoiceline",
            name="barcode",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AlterField(
            model_name="invoiceline",
            name="sku",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
