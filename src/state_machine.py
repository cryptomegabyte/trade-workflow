"""State machine for managing trade workflow transitions."""

from typing import Optional

from .enums import ActionType, TradeState
from .exceptions import InvalidStateTransitionError, TerminalStateError


class TradeStateMachine:
    """Manages state transitions and validates workflow rules.
    
    Implements the state machine logic for the trade approval workflow,
    including transition validation and state-specific rules.
    """

    # Define valid transitions: current_state -> [allowed_actions]
    TRANSITIONS: dict[TradeState, list[ActionType]] = {
        TradeState.DRAFT: [ActionType.SUBMIT],
        TradeState.PENDING_APPROVAL: [
            ActionType.ACCEPT,
            ActionType.UPDATE,
            ActionType.CANCEL,
        ],
        TradeState.NEEDS_REAPPROVAL: [
            ActionType.APPROVE,
            ActionType.CANCEL,
        ],
        TradeState.APPROVED: [
            ActionType.SEND_TO_EXECUTE,
            ActionType.CANCEL,
        ],
        TradeState.SENT_TO_COUNTERPARTY: [
            ActionType.BOOK,
            ActionType.CANCEL,
        ],
        TradeState.EXECUTED: [],  # Terminal state
        TradeState.CANCELLED: [],  # Terminal state
    }

    # Define resulting state for each action from each state
    STATE_TRANSITIONS: dict[tuple[TradeState, ActionType], TradeState] = {
        # From Draft
        (TradeState.DRAFT, ActionType.SUBMIT): TradeState.PENDING_APPROVAL,
        # From PendingApproval
        (TradeState.PENDING_APPROVAL, ActionType.ACCEPT): TradeState.APPROVED,
        (TradeState.PENDING_APPROVAL, ActionType.UPDATE): TradeState.NEEDS_REAPPROVAL,
        (TradeState.PENDING_APPROVAL, ActionType.CANCEL): TradeState.CANCELLED,
        # From NeedsReapproval
        (TradeState.NEEDS_REAPPROVAL, ActionType.APPROVE): TradeState.APPROVED,
        (TradeState.NEEDS_REAPPROVAL, ActionType.CANCEL): TradeState.CANCELLED,
        # From Approved
        (TradeState.APPROVED, ActionType.SEND_TO_EXECUTE): TradeState.SENT_TO_COUNTERPARTY,
        (TradeState.APPROVED, ActionType.CANCEL): TradeState.CANCELLED,
        # From SentToCounterparty
        (TradeState.SENT_TO_COUNTERPARTY, ActionType.BOOK): TradeState.EXECUTED,
        (TradeState.SENT_TO_COUNTERPARTY, ActionType.CANCEL): TradeState.CANCELLED,
    }

    @classmethod
    def can_transition(cls, current_state: TradeState, action: ActionType) -> bool:
        """Check if an action is allowed from the current state.
        
        Args:
            current_state: Current state of the trade
            action: Action to be performed
            
        Returns:
            True if transition is allowed, False otherwise
        """
        allowed_actions = cls.TRANSITIONS.get(current_state, [])
        return action in allowed_actions

    @classmethod
    def get_next_state(cls, current_state: TradeState, action: ActionType) -> TradeState:
        """Get the resulting state after performing an action.
        
        Args:
            current_state: Current state of the trade
            action: Action to be performed
            
        Returns:
            The resulting state after the action
            
        Raises:
            InvalidStateTransitionError: If transition is not allowed
        """
        if current_state.is_terminal():
            raise TerminalStateError(
                f"Cannot perform action {action.value} on trade in terminal state "
                f"{current_state.value}"
            )

        if not cls.can_transition(current_state, action):
            allowed = cls.TRANSITIONS.get(current_state, [])
            allowed_str = ", ".join(a.value for a in allowed) if allowed else "none"
            raise InvalidStateTransitionError(
                f"Action {action.value} is not allowed from state {current_state.value}. "
                f"Allowed actions: {allowed_str}"
            )

        next_state = cls.STATE_TRANSITIONS.get((current_state, action))
        if next_state is None:
            # This should never happen if TRANSITIONS and STATE_TRANSITIONS are in sync
            raise InvalidStateTransitionError(
                f"No state transition defined for {current_state.value} + {action.value}"
            )

        return next_state

    @classmethod
    def validate_transition(
        cls, current_state: TradeState, action: ActionType
    ) -> TradeState:
        """Validate and return the next state for a transition.
        
        This is the main method to use for state transitions.
        
        Args:
            current_state: Current state of the trade
            action: Action to be performed
            
        Returns:
            The resulting state after the action
            
        Raises:
            StateTransitionError: If transition is not allowed
        """
        return cls.get_next_state(current_state, action)

    @classmethod
    def get_allowed_actions(cls, current_state: TradeState) -> list[ActionType]:
        """Get list of allowed actions from the current state.
        
        Args:
            current_state: Current state of the trade
            
        Returns:
            List of allowed actions (empty for terminal states)
        """
        return cls.TRANSITIONS.get(current_state, [])

    @classmethod
    def is_terminal_state(cls, state: TradeState) -> bool:
        """Check if a state is terminal (no further transitions allowed).
        
        Args:
            state: State to check
            
        Returns:
            True if state is terminal, False otherwise
        """
        return state.is_terminal()
