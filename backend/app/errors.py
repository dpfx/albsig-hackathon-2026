"""Domain errors with a stable code (ErrorCode in schemas.py) that the frontend translates.

    raise api_error(404, ErrorCode.EXAMPLE_NOT_FOUND, "Beispiel nicht gefunden.", example_id=42)

Response body (schema ApiError): {"detail": {"code": …, "params": {…}, "message": …}}.
List the status on the route, e.g. `responses={404: {"model": ApiError}}`, so Swagger and the
frontend types know it.
"""

from fastapi import HTTPException

from app.schemas import ApiErrorDetail, ErrorCode


def api_error(
    status_code: int, code: ErrorCode, message: str, **params: str | int | float
) -> HTTPException:
    """Build the exception; `message` is the German fallback, `params` fill the UI text."""
    detail = ApiErrorDetail(code=code, params=params, message=message)
    return HTTPException(status_code=status_code, detail=detail.model_dump(mode="json"))
