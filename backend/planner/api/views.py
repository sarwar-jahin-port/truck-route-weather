from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Report that the API is running, without calling outside services."""

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})
