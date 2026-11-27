from typing import Any

from django.db import migrations


def backfill_zone_snapshots(apps: Any, schema_editor: Any) -> None:
    order_model = apps.get_model("orders", "Order")
    delivery_zone_model = apps.get_model("orders", "DeliveryZone")
    zones = {
        zone.id: zone
        for zone in delivery_zone_model.objects.using(schema_editor.connection.alias)
        .all()
        .iterator()
    }
    for order in (
        order_model.objects.using(schema_editor.connection.alias)
        .only("id", "delivery_zone_id")
        .iterator()
    ):
        zone = zones.get(order.delivery_zone_id)
        if zone is None:
            continue
        order_model.objects.using(schema_editor.connection.alias).filter(pk=order.pk).update(
            delivery_zone_fee_syp=zone.delivery_fee_syp,
            delivery_zone_free_threshold_syp=zone.free_delivery_threshold_syp,
        )


class Migration(migrations.Migration):
    dependencies = [("orders", "0003_invoice_invoiceline_invoicesequence_and_more")]

    operations = [
        migrations.RunPython(backfill_zone_snapshots, migrations.RunPython.noop),
    ]
