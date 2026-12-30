
from typing import cast
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from sqlalchemy.exc import IntegrityError, OperationalError, InterfaceError, TimeoutError as PoolTimeout
from starlette.types import ExceptionHandler

from backend.app.core.exceptions import AppException
from backend.app.core.logging import get_logger
from backend.app.schemas.error import ErrorResponse

logger = get_logger(__name__)

STATUS_MESSAGES = {400:'Invalid request.',401:'Your session expired. Sign in again.',403:'Your account does not have permission for this action.',404:'This record is unavailable.',405:'This action is not supported.',408:'Request timed out. Refresh the record before retrying.',413:'Request exceeds the upload limit.',415:'Unsupported request content type.',409:'State changed. Reload the record before retrying.',422:'Check the required fields and try again.',429:'Too many requests. Try again shortly.',503:'Service temporarily unavailable. Try again later.'}
# Only fixed, reviewed business-rule strings reach the public API. Never echo database or provider errors.
SAFE_RULES = frozenset({
    'Use the Department administrator portal for this code.',
    'Use the Officer portal for this code.',

    'Department administrator already active or pending',
    'Verified sign-in email required',
    'Reissue the invitation for the new staff role',
    'Staff email changed. Contact your administrator.',
    'Department administrators require a single-use email-bound invitation',
    'Sign in with the verified email used for this invitation.',
    'Department name already exists',
    'Department code already exists',
    'Department already exists',
    'Choose exactly one department',
    'Confirm the new staff role',
    'Approval no longer pending',
    'Invitation no longer pending',

    'Resolution evidence exceeds the upload limit.','Continue securely in the portal','Consent unavailable or expired','Subscription limit reached','Citizen photo limit reached','Transfer requires an ordinary unassigned triage case','Channel not available for this account','A matching verified sign-in email is required','Verification already pending. Wait for expiry or withdraw consent to restart.','Verify channel first','External intake unavailable','Review current draft version first','Choose an exact category','Incident relationship changed','Incident cases are no longer compatible','Incident group requires independent review',
    "Before and after observations must be paired",
    "Before and after photos must be paired",
    "Before and after photos must differ",
    "Invalid photo evidence",
    "One photo pair per proposal",
    "Photos unavailable for protected cases",
    "Dispute reason required",
    "Review outcome and reason required",
    "Text required",
    "Independent dispute review required before new assignment",
    "Reopened grievance requires a fresh work cycle",
    "Current human approval required",
    "Assignment reason required",
    "Assignee unavailable",
    "Dependency cycle",
    "Pending support request required",
    "Support request state changed",
    "Support route already exists",
    "Event cannot be retried",
    "Policy unavailable or ambiguous",
    "Routing unavailable",
    "Category unavailable",
    "Open work order required",
    "Staff email already assigned",
    "Staff email already approved",
    "Valid operational email required",
    "Invalid department scope",
    "Active department required",
    "At least one administrator must remain active",
    "Use a separate account without a citizen profile",
    "Version conflict",
    "Invalid dependencies or order limit",
    'Draft state or version conflict','Draft expired','Idempotency conflict','Required grievance fields missing',
    'Complete citizen profile first','Category routing unavailable','Department unavailable','SLA configuration unavailable',
    'Resolution state or version conflict','Independent reviewer required','Independent dispute reviewer required',
    'Mandatory dependency incomplete','Invalid order transition','Evidence must reference completed work on this grievance',
    'Officer designation and acknowledgement required','Resolution evidence required','Evidence required for every participating department','Active staff department required','Work order belongs to a previous cycle','Work order title and instructions required','Pending or unfinished departmental support','Assignee unavailable or workload capacity reached','Assigned officer required','Already acknowledged','No overdue prerequisite','Dependency escalation already recorded','Confirmed routing required','Assignment not ready','Review assigned to another reviewer','Policy or routing changed; review blocked','Reassign active work or pending reviews before changing staff access','Invitation department unavailable','No open dependencies','Assignment unavailable or invalid reassignment','Work order dependencies incomplete','Case state or version conflict','Review state or version conflict','Invalid case reference','Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code.'
})

async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    status=exc.status_code
    if request.url.path.endswith('/workspace/enroll') and status in (401,403,409,422,429,503):
        # Only fixed strings are logged. Never record the invitation, identity,
        # access token, request body or provider response.
        reason=exc.detail if isinstance(exc.detail,str) and exc.detail in SAFE_RULES else 'enrollment authorization or service failure'
        logger.warning('Staff enrollment rejected: status=%s reason=%s',status,reason)
    if status == 401 and exc.detail == 'Invalid credentials':
        detail = 'Incorrect email or password.'
    else:
        detail=exc.detail if isinstance(exc.detail,str) and exc.detail in SAFE_RULES and status in (400,403,409,413,422) else STATUS_MESSAGES.get(status,'Service temporarily unavailable. Try again later.' if status>=500 else 'Request failed.')
    body=ErrorResponse(code=f'HTTP_{status}',message=detail,request_id=getattr(request.state,'request_id',None)).model_dump()
    # Keep the detail field for existing clients; never return raw exception objects.
    return JSONResponse(status_code=status,content={**body,'detail':detail},headers=exc.headers)

async def database_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    conflict=isinstance(exc,IntegrityError)
    status=409 if conflict else 503
    logger.warning('Database operation failed: %s',type(exc).__name__)
    body=ErrorResponse(code='DATABASE_CONFLICT' if conflict else 'DATABASE_UNAVAILABLE',message=STATUS_MESSAGES[status],request_id=getattr(request.state,'request_id',None))
    return JSONResponse(status_code=status,content=body.model_dump(),headers={'Retry-After':'5'} if not conflict else None)



async def app_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle expected application exceptions."""

    if not isinstance(exc, AppException):
        raise TypeError("Expected an AppException")

    request_id = getattr(request.state, "request_id", None)

    response = ErrorResponse(
        code=exc.code,
        message=exc.message,
        details=exc.details,
        request_id=request_id,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(),
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle invalid API request data."""

    request_id = getattr(request.state, "request_id", None)

    response = ErrorResponse(
        code="REQUEST_VALIDATION_ERROR",
        message="The request contains invalid data.",
        details={"errors": [{"loc": e["loc"][:1] if e["type"] == "extra_forbidden" else e["loc"], "type": e["type"]} for e in exc.errors()[:50]]},
        request_id=request_id,
    )

    return JSONResponse(
        status_code=422,
        content=response.model_dump(mode="json"),
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected internal application errors."""

    request_id = getattr(request.state, "request_id", None)

    # Log stack locations without exception text, locals, SQL, request bodies, or secrets.
    frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    frame_summary = ' <- '.join(
        f"{frame.filename.rsplit('/', 1)[-1]}:{frame.lineno}:{frame.name}"
        for frame in frames[-12:]
    ) or 'unavailable'
    logger.error(
        'Unhandled application exception: %s frames=%s',
        type(exc).__name__,
        frame_summary,
        extra={'request_id': request_id},
    )

    response = ErrorResponse(
        code="INTERNAL_SERVER_ERROR",
        message="Service temporarily unavailable. Try again later.",
        request_id=request_id,
    )

    return JSONResponse(
        status_code=500,
        content=response.model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers."""

    app.add_exception_handler(
        AppException,
        app_exception_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        cast(ExceptionHandler, validation_exception_handler),
    )

    app.add_exception_handler(HTTPException,cast(ExceptionHandler,http_exception_handler))
    for cls in (IntegrityError,OperationalError,InterfaceError,PoolTimeout):
        app.add_exception_handler(cls,database_exception_handler)
    app.add_exception_handler(Exception,unexpected_exception_handler)
