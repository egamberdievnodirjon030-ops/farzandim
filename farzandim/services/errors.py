class AppError(Exception):
    """Foydalanuvchiga ko'rsatiladigan xato (API javobi: {"error": ...})."""

    def __init__(self, msg: str, status: int = 400, code: str = "error"):
        super().__init__(msg)
        self.status = status
        self.code = code
