import logging

from django.http import JsonResponse
from django.utils.cache import add_never_cache_headers

from .monitoring import monitor


class PrivateApiMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith("/api/"):
            add_never_cache_headers(response)
            monitor.observe(request.path_info, response.status_code)
        return response

    def process_exception(self, request, exception):
        if request.path_info.startswith("/api/"):
            logging.getLogger(__name__).error("API failure (%s)", type(exception).__name__)
            return JsonResponse({"message": "Analysis service unavailable."}, status=500)


class RequestLogFilter(logging.Filter):
    def filter(self, record):
        # Access lines, exception text and request objects can include private inputs.
        record.msg = "HTTP request (status %s)"
        record.args = (getattr(record, "status_code", "unknown"),)
        record.exc_info = record.exc_text = record.stack_info = None
        record.__dict__.pop("request", None)
        return True
