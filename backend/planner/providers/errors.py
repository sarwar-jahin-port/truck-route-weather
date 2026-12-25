class ProviderError(Exception):
    """An outside service could not give a usable answer."""


class RoutingUnavailable(ProviderError):
    """The routing service failed, and trying again later may work."""


class NoRouteFound(ProviderError):
    """No road connects the places."""
