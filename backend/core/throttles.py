from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    """Applied to login / register / refresh to slow down credential stuffing."""
    scope = "auth"


class GuestRateThrottle(AnonRateThrottle):
    """New guest accounts per IP (each one gets its own AI quota)."""
    scope = "guest"


class AIRateThrottle(UserRateThrottle):
    scope = "ai"


class YouTubeRateThrottle(UserRateThrottle):
    scope = "youtube"


class OTPRateThrottle(AnonRateThrottle):
    """Sending / checking verification codes (per IP)."""
    scope = "otp"


class ExportRateThrottle(UserRateThrottle):
    scope = "export"


class STTRateThrottle(UserRateThrottle):
    """Server speech-to-text uploads (costs provider credits)."""
    scope = "stt"

