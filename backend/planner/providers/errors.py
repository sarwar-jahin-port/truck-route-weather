class ProviderError(Exception):
    """An outside service could not give a usable answer."""


class RoutingUnavailable(ProviderError):
    """The routing service failed, and trying again later may work."""


class NoRouteFound(ProviderError):
    """No road connects the places."""


class PlacesUnavailable(ProviderError):
    """The place search failed, and trying again later may work."""


class WeatherUnavailable(ProviderError):
    """The weather service failed, and trying again later may work."""


class WeatherRateLimited(WeatherUnavailable):
    """The weather service refuses more calls for now."""

    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__("The weather service is busy.")
        self.retry_after_seconds = retry_after_seconds
