from rest_framework.pagination import PageNumberPagination  # type: ignore[import-untyped]


class StandardPageNumberPagination(PageNumberPagination):  # type: ignore[misc]
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100
