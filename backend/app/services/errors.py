class ServiceError(Exception):
    """Domain/guardrail error raised by app.services and mapped cleanly by REST and MCP."""

    def __init__(self, code: str, message: str, http_status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
