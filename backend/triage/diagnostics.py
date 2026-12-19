from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .monitoring import logger


class CrashReport(APIView):
    """Accept only coarse categories. Never log the request or exception details."""
    throttle_scope = "crash_report"
    parser_classes = [JSONParser]

    def post(self, request):
        if not isinstance(request.data, dict) or set(request.data) != {"kind"}:
            return Response(status=400)
        kind = request.data["kind"]
        if kind not in ("framework", "async"):
            return Response(status=400)
        logger.warning("mobile_error kind=%s", kind)
        return Response({"received": True})
