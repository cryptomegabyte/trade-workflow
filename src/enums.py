"""Enumerations for trade states, actions, and other constants."""

from enum import Enum


class TradeState(str, Enum):
    """Enumeration of possible trade states in the workflow.
    
    States flow from Draft through various approval stages to terminal states
    (Executed or Cancelled).
    """

    DRAFT = "Draft"
    PENDING_APPROVAL = "PendingApproval"
    NEEDS_REAPPROVAL = "NeedsReapproval"
    APPROVED = "Approved"
    SENT_TO_COUNTERPARTY = "SentToCounterparty"
    EXECUTED = "Executed"
    CANCELLED = "Cancelled"

    def is_terminal(self) -> bool:
        """Check if this state is a terminal state (no further transitions allowed)."""
        return self in (TradeState.EXECUTED, TradeState.CANCELLED)


class ActionType(str, Enum):
    """Enumeration of possible actions that can be performed on a trade."""

    SUBMIT = "Submit"
    ACCEPT = "Accept"
    APPROVE = "Approve"
    CANCEL = "Cancel"
    UPDATE = "Update"
    SEND_TO_EXECUTE = "SendToExecute"
    BOOK = "Book"


class Direction(str, Enum):
    """Trade direction."""

    BUY = "Buy"
    SELL = "Sell"


class Style(str, Enum):
    """Contract style."""

    FORWARD = "Forward"
