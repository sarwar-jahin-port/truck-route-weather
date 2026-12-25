from django.conf import settings
from rest_framework.request import Request
from rest_framework.throttling import ScopedRateThrottle


class VisitorThrottle(ScopedRateThrottle):
    """Counts requests for each visitor.

    Behind a proxy, every connection comes from the proxy, so the visitor's address has to come
    from a header. It must be one that the proxy always sets itself, or visitors could fake it.
    """

    def get_ident(self, request: Request) -> str:
        header = settings.VISITOR_ADDRESS_HEADER
        return (header and request.headers.get(header)) or request.META["REMOTE_ADDR"]
