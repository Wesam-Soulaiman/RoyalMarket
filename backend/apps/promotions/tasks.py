from celery import shared_task  # type: ignore[import-untyped]

from apps.promotions.banner_services import process_marketing_banner


@shared_task(  # type: ignore[untyped-decorator]
    name="promotions.process_marketing_banner",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def process_marketing_banner_task(banner_id: str) -> None:
    process_marketing_banner(banner_id)
