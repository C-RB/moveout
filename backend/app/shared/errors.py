class ApiError(Exception):
    """Error de negocio con el estado y el código que define el contrato."""

    def __init__(self, status: int, code: str, details: list | None = None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.details = details or []
