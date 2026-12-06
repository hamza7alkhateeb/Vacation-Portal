from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Default for all list endpoints: ?page=N&page_size=M.

    Response: {"count", "next", "previous", "results"}.
    """

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
