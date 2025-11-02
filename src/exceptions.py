"""Custom exceptions for the trade approval system."""


class TradeWorkflowException(Exception):
    """Base exception for all trade workflow errors."""

    pass


class ValidationError(TradeWorkflowException):
    """Raised when trade data validation fails."""

    pass


class InvalidTradeDataError(ValidationError):
    """Raised when trade data is invalid or incomplete."""

    pass


class InvalidDateOrderError(ValidationError):
    """Raised when trade dates are not in correct order."""

    pass


class InvalidCurrencyError(ValidationError):
    """Raised when currency code is invalid or not in ISO 4217 format."""

    pass


class InvalidUnderlyingError(ValidationError):
    """Raised when notional currency is not part of underlying currencies."""

    pass


class StateTransitionError(TradeWorkflowException):
    """Raised when an invalid state transition is attempted."""

    pass


class InvalidStateTransitionError(StateTransitionError):
    """Raised when transition is not allowed from current state."""

    pass


class TerminalStateError(StateTransitionError):
    """Raised when attempting to transition from a terminal state."""

    pass


class AuthorizationError(TradeWorkflowException):
    """Raised when user is not authorized to perform an action."""

    pass


class UnauthorizedActionError(AuthorizationError):
    """Raised when user attempts an action they're not permitted to perform."""

    pass


class RequesterCannotApproveError(AuthorizationError):
    """Raised when requester attempts to approve their own trade."""

    pass


class TradeNotFoundError(TradeWorkflowException):
    """Raised when a trade with given ID is not found."""

    pass


class InvalidVersionError(TradeWorkflowException):
    """Raised when an invalid version number is requested."""

    pass
