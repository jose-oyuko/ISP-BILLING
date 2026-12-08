from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """?page=2&page_size=50. Never more than 100 rows per page."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100
