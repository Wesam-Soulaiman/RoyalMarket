from celery import shared_task  # type: ignore[import-untyped]

from apps.catalog.image_services import process_product_image


@shared_task(  # type: ignore[untyped-decorator]
    name="catalog.process_product_image",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def process_product_image_task(image_id: str) -> None:
    process_product_image(image_id)
