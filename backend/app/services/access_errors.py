class AccessError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        *,
        field: str | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.title = title
        self.errors = [{"field": field, "code": code}] if field else []
        self.headers = headers or {}


def invalid_session() -> AccessError:
    return AccessError(
        401,
        "INVALID_SESSION",
        "Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def access_denied() -> AccessError:
    return AccessError(
        403, "ACCESS_DENIED", "This action is unavailable for your role."
    )


def classroom_not_found() -> AccessError:
    return AccessError(404, "CLASSROOM_NOT_FOUND", "Classroom not found.")
