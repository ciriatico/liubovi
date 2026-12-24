class LiuboviError(Exception):
    """Base for every error the application knows how to explain to a user."""

    code = "error"


class NotFound(LiuboviError):
    code = "not_found"


class InvalidInput(LiuboviError):
    code = "invalid_input"


class NotSignedIn(LiuboviError):
    code = "not_signed_in"


class WrongPassword(LiuboviError):
    code = "wrong_password"


class ProviderUnavailable(LiuboviError):
    """The provider was never configured (missing key, unknown name)."""

    code = "provider_unavailable"


class ProviderFailed(LiuboviError):
    """The provider was called and did not give a usable answer."""

    code = "provider_failed"
