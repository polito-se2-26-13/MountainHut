from server.models.error.app_error import AppError

class UnsupportedError(AppError):
    """Not found error (415)"""
    
    def __init__(self, message: str):
        super().__init__(message, 415)
        self.name = "UnsupportedError"