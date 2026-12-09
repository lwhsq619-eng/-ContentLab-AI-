class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


class EmailAlreadyRegistered(AppError):
    def __init__(self) -> None:
        super().__init__(409, "email_already_registered", "An account with this email already exists.")


class InvalidCredentials(AppError):
    def __init__(self) -> None:
        super().__init__(401, "invalid_credentials", "Email or password is incorrect.")


class AuthenticationRequired(AppError):
    def __init__(self) -> None:
        super().__init__(401, "authentication_required", "Please sign in to continue.")


class CaptchaInvalid(AppError):
    def __init__(self) -> None:
        super().__init__(400, "captcha_invalid", "Captcha is incorrect or expired.")


class AdminRequired(AppError):
    def __init__(self) -> None:
        super().__init__(403, "admin_required", "Administrator access is required.")


class InvalidAdminInvite(AppError):
    def __init__(self) -> None:
        super().__init__(403, "invalid_admin_invite", "Administrator invite code is invalid.")

