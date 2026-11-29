from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    """Applied to login / register / refresh to slow down credential stuffing."""
    scope = "auth"


class AIRateThrottle(UserRateThrottle):
    scope = "ai"


class YouTubeRateThrottle(UserRateThrottle):
    scope = "youtube"
