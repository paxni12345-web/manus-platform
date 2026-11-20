"""API ASGI middleware package exports.

Callers: apps.api.main, FastAPI app configuration tests.
Constraints: Re-export barrel only.
"""

from apps.api.middleware.cors import (
    CorsMiddleware,
    create_cors_config,
    is_origin_allowed,
)
from apps.api.middleware.error_handler import (
    ErrorHandlerMiddleware,
    app_error_to_payload,
    exception_to_payload,
    register_exception_handlers,
)
from apps.api.middleware.request_id import (
    REQUEST_ID_HEADER,
    RequestIdMiddleware,
    get_current_request_id,
    sanitize_request_id,
)
from apps.api.middleware.security_headers import (
    DEFAULT_CSP,
    SecurityHeadersMiddleware,
    build_security_headers,
)

__all__ = [
    "CorsMiddleware",
    "DEFAULT_CSP",
    "ErrorHandlerMiddleware",
    "REQUEST_ID_HEADER",
    "RequestIdMiddleware",
    "SecurityHeadersMiddleware",
    "app_error_to_payload",
    "build_security_headers",
    "create_cors_config",
    "exception_to_payload",
    "get_current_request_id",
    "is_origin_allowed",
    "register_exception_handlers",
    "sanitize_request_id",
]
