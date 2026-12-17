"""NoBarrier-AI services. Cloud (gemini_service) and local (ollama_service) engines are kept separate."""


class ServiceError(Exception):
    """A safe, user-facing error. `message` never contains secrets or raw exception text."""

    def __init__(self, message: str, status: int = 500, code: str = "service_error"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
