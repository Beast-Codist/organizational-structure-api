from fastapi import HTTPException, status


class NotFoundException(HTTPException):
    """Исключение для случая, когда ресурс не найден (404)"""

    def __init__(self, detail: str = "Resource not found"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail
        )


class ConflictException(HTTPException):
    """Исключение для конфликтов бизнес-логики (409)"""

    def __init__(self, detail: str = "Conflict occurred"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail
        )


class BadRequestException(HTTPException):
    """Исключение для некорректных запросов (400)"""

    def __init__(self, detail: str = "Bad request"):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )
        