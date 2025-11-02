"""Tests for enums module."""

import pytest

from src.enums import ActionType, Direction, Style, TradeState


class TestTradeState:
    """Tests for TradeState enum."""

    def test_all_states_defined(self) -> None:
        """Test that all required states are defined."""
        expected_states = {
            "Draft",
            "PendingApproval",
            "NeedsReapproval",
            "Approved",
            "SentToCounterparty",
            "Executed",
            "Cancelled",
        }
        actual_states = {state.value for state in TradeState}
        assert actual_states == expected_states

    def test_terminal_states(self) -> None:
        """Test that terminal states are correctly identified."""
        assert TradeState.EXECUTED.is_terminal()
        assert TradeState.CANCELLED.is_terminal()

    def test_non_terminal_states(self) -> None:
        """Test that non-terminal states are correctly identified."""
        assert not TradeState.DRAFT.is_terminal()
        assert not TradeState.PENDING_APPROVAL.is_terminal()
        assert not TradeState.NEEDS_REAPPROVAL.is_terminal()
        assert not TradeState.APPROVED.is_terminal()
        assert not TradeState.SENT_TO_COUNTERPARTY.is_terminal()


class TestActionType:
    """Tests for ActionType enum."""

    def test_all_actions_defined(self) -> None:
        """Test that all required actions are defined."""
        expected_actions = {
            "Submit",
            "Accept",
            "Approve",
            "Cancel",
            "Update",
            "SendToExecute",
            "Book",
        }
        actual_actions = {action.value for action in ActionType}
        assert actual_actions == expected_actions


class TestDirection:
    """Tests for Direction enum."""

    def test_directions_defined(self) -> None:
        """Test that Buy and Sell are defined."""
        assert Direction.BUY.value == "Buy"
        assert Direction.SELL.value == "Sell"


class TestStyle:
    """Tests for Style enum."""

    def test_forward_defined(self) -> None:
        """Test that Forward style is defined."""
        assert Style.FORWARD.value == "Forward"
