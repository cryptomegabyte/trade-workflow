"""Tests for state machine module."""

import pytest

from src.enums import ActionType, TradeState
from src.exceptions import InvalidStateTransitionError, TerminalStateError
from src.state_machine import TradeStateMachine


class TestCanTransition:
    """Tests for checking if transitions are allowed."""

    def test_draft_can_submit(self) -> None:
        """Test that Draft state allows Submit action."""
        assert TradeStateMachine.can_transition(TradeState.DRAFT, ActionType.SUBMIT)

    def test_pending_approval_allowed_actions(self) -> None:
        """Test allowed actions from PendingApproval state."""
        assert TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.ACCEPT
        )
        assert TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.UPDATE
        )
        assert TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.CANCEL
        )

    def test_pending_approval_disallowed_actions(self) -> None:
        """Test disallowed actions from PendingApproval state."""
        assert not TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.SUBMIT
        )
        assert not TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.APPROVE
        )
        assert not TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.SEND_TO_EXECUTE
        )
        assert not TradeStateMachine.can_transition(
            TradeState.PENDING_APPROVAL, ActionType.BOOK
        )

    def test_terminal_states_no_transitions(self) -> None:
        """Test that terminal states have no allowed transitions."""
        assert not TradeStateMachine.can_transition(TradeState.EXECUTED, ActionType.CANCEL)
        assert not TradeStateMachine.can_transition(
            TradeState.CANCELLED, ActionType.APPROVE
        )


class TestGetNextState:
    """Tests for getting the next state after an action."""

    def test_submit_transition(self) -> None:
        """Test Draft -> Submit -> PendingApproval."""
        next_state = TradeStateMachine.get_next_state(TradeState.DRAFT, ActionType.SUBMIT)
        assert next_state == TradeState.PENDING_APPROVAL

    def test_accept_transition(self) -> None:
        """Test PendingApproval -> Accept -> Approved."""
        next_state = TradeStateMachine.get_next_state(
            TradeState.PENDING_APPROVAL, ActionType.ACCEPT
        )
        assert next_state == TradeState.APPROVED

    def test_update_transition(self) -> None:
        """Test PendingApproval -> Update -> NeedsReapproval."""
        next_state = TradeStateMachine.get_next_state(
            TradeState.PENDING_APPROVAL, ActionType.UPDATE
        )
        assert next_state == TradeState.NEEDS_REAPPROVAL

    def test_approve_transition(self) -> None:
        """Test NeedsReapproval -> Approve -> Approved."""
        next_state = TradeStateMachine.get_next_state(
            TradeState.NEEDS_REAPPROVAL, ActionType.APPROVE
        )
        assert next_state == TradeState.APPROVED

    def test_send_to_execute_transition(self) -> None:
        """Test Approved -> SendToExecute -> SentToCounterparty."""
        next_state = TradeStateMachine.get_next_state(
            TradeState.APPROVED, ActionType.SEND_TO_EXECUTE
        )
        assert next_state == TradeState.SENT_TO_COUNTERPARTY

    def test_book_transition(self) -> None:
        """Test SentToCounterparty -> Book -> Executed."""
        next_state = TradeStateMachine.get_next_state(
            TradeState.SENT_TO_COUNTERPARTY, ActionType.BOOK
        )
        assert next_state == TradeState.EXECUTED

    def test_cancel_transitions(self) -> None:
        """Test Cancel from various states -> Cancelled."""
        states = [
            TradeState.PENDING_APPROVAL,
            TradeState.NEEDS_REAPPROVAL,
            TradeState.APPROVED,
            TradeState.SENT_TO_COUNTERPARTY,
        ]
        for state in states:
            next_state = TradeStateMachine.get_next_state(state, ActionType.CANCEL)
            assert next_state == TradeState.CANCELLED

    def test_invalid_transition_raises_error(self) -> None:
        """Test that invalid transitions raise InvalidStateTransitionError."""
        with pytest.raises(InvalidStateTransitionError, match="not allowed"):
            TradeStateMachine.get_next_state(TradeState.DRAFT, ActionType.ACCEPT)

    def test_terminal_state_raises_error(self) -> None:
        """Test that transitions from terminal states raise TerminalStateError."""
        with pytest.raises(TerminalStateError, match="terminal state"):
            TradeStateMachine.get_next_state(TradeState.EXECUTED, ActionType.CANCEL)

        with pytest.raises(TerminalStateError, match="terminal state"):
            TradeStateMachine.get_next_state(TradeState.CANCELLED, ActionType.SUBMIT)


class TestGetAllowedActions:
    """Tests for getting allowed actions from a state."""

    def test_draft_allowed_actions(self) -> None:
        """Test allowed actions from Draft state."""
        allowed = TradeStateMachine.get_allowed_actions(TradeState.DRAFT)
        assert allowed == [ActionType.SUBMIT]

    def test_pending_approval_allowed_actions(self) -> None:
        """Test allowed actions from PendingApproval state."""
        allowed = TradeStateMachine.get_allowed_actions(TradeState.PENDING_APPROVAL)
        assert set(allowed) == {ActionType.ACCEPT, ActionType.UPDATE, ActionType.CANCEL}

    def test_needs_reapproval_allowed_actions(self) -> None:
        """Test allowed actions from NeedsReapproval state."""
        allowed = TradeStateMachine.get_allowed_actions(TradeState.NEEDS_REAPPROVAL)
        assert set(allowed) == {ActionType.APPROVE, ActionType.CANCEL}

    def test_approved_allowed_actions(self) -> None:
        """Test allowed actions from Approved state."""
        allowed = TradeStateMachine.get_allowed_actions(TradeState.APPROVED)
        assert set(allowed) == {ActionType.SEND_TO_EXECUTE, ActionType.CANCEL}

    def test_sent_to_counterparty_allowed_actions(self) -> None:
        """Test allowed actions from SentToCounterparty state."""
        allowed = TradeStateMachine.get_allowed_actions(TradeState.SENT_TO_COUNTERPARTY)
        assert set(allowed) == {ActionType.BOOK, ActionType.CANCEL}

    def test_terminal_states_no_allowed_actions(self) -> None:
        """Test that terminal states have no allowed actions."""
        assert TradeStateMachine.get_allowed_actions(TradeState.EXECUTED) == []
        assert TradeStateMachine.get_allowed_actions(TradeState.CANCELLED) == []


class TestStateMachineEdgeCases:
    """Tests for edge cases in state machine."""

    def test_missing_state_transition_mapping(self, monkeypatch) -> None:
        """Test that missing STATE_TRANSITIONS entry raises error."""
        # Save original
        original_state_transitions = TradeStateMachine.STATE_TRANSITIONS.copy()
        
        # Create a copy with a missing entry
        modified_transitions = original_state_transitions.copy()
        # Remove one valid transition from STATE_TRANSITIONS
        del modified_transitions[(TradeState.DRAFT, ActionType.SUBMIT)]
        
        # Monkey patch
        monkeypatch.setattr(
            TradeStateMachine,
            "STATE_TRANSITIONS",
            modified_transitions
        )
        
        # This should trigger the defensive error on line 104
        with pytest.raises(
            InvalidStateTransitionError,
            match="No state transition defined"
        ):
            TradeStateMachine.get_next_state(TradeState.DRAFT, ActionType.SUBMIT)


class TestIsTerminalState:
    """Tests for checking if a state is terminal."""

    def test_executed_is_terminal(self) -> None:
        """Test that Executed is a terminal state."""
        assert TradeStateMachine.is_terminal_state(TradeState.EXECUTED)

    def test_cancelled_is_terminal(self) -> None:
        """Test that Cancelled is a terminal state."""
        assert TradeStateMachine.is_terminal_state(TradeState.CANCELLED)

    def test_non_terminal_states(self) -> None:
        """Test that non-terminal states are not identified as terminal."""
        non_terminal = [
            TradeState.DRAFT,
            TradeState.PENDING_APPROVAL,
            TradeState.NEEDS_REAPPROVAL,
            TradeState.APPROVED,
            TradeState.SENT_TO_COUNTERPARTY,
        ]
        for state in non_terminal:
            assert not TradeStateMachine.is_terminal_state(state)
