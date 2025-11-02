"""Tests for TradeManager - main API."""

from datetime import date
from decimal import Decimal

import pytest

from src.enums import TradeState
from src.exceptions import (
    InvalidVersionError,
    RequesterCannotApproveError,
    StateTransitionError,
    TradeNotFoundError,
    UnauthorizedActionError,
    ValidationError,
)
from src.trade_manager import TradeManager


@pytest.fixture
def manager() -> TradeManager:
    """Create a fresh TradeManager instance for each test."""
    return TradeManager()


@pytest.fixture
def valid_trade_details() -> dict:
    """Create valid trade details for testing."""
    return {
        "trading_entity": "Goldman Sachs",
        "counterparty": "JP Morgan",
        "direction": "Buy",
        "style": "Forward",
        "notional_currency": "USD",
        "notional_amount": Decimal("1000000"),
        "underlying": ["USD", "EUR"],
        "trade_date": date(2025, 11, 1),
        "value_date": date(2025, 11, 15),
        "delivery_date": date(2025, 12, 1),
    }


@pytest.fixture
def execution_confirmation() -> dict:
    """Create valid execution confirmation for testing."""
    from datetime import datetime, timezone
    
    return {
        "execution_time": datetime.now(timezone.utc),
        "strike": Decimal("1.0850"),
        "confirmation_id": "EXEC-12345",
    }


class TestSubmit:
    """Tests for submit action."""

    def test_submit_creates_trade(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that submit creates a new trade."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        assert trade_id.startswith("TRD-")
        assert manager.get_trade_state(trade_id) == TradeState.PENDING_APPROVAL

    def test_submit_creates_history_entry(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that submit creates a history entry."""
        trade_id = manager.submit("user1", valid_trade_details)
        history = manager.get_trade_history(trade_id)
        
        assert len(history) == 1
        assert history[0].user_id == "user1"
        assert history[0].action.value == "Submit"
        assert history[0].from_state == TradeState.DRAFT
        assert history[0].to_state == TradeState.PENDING_APPROVAL

    def test_submit_invalid_data_raises_error(self, manager: TradeManager) -> None:
        """Test that submitting invalid data raises ValidationError."""
        invalid_trade = {
            "notional_currency": "XXX",  # Invalid currency
            "notional_amount": Decimal("1000000"),
            "underlying": ["USD", "EUR"],
        }
        
        with pytest.raises(ValidationError):
            manager.submit("user1", invalid_trade)

    def test_submit_stores_requester(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that submit stores the requester ID."""
        trade_id = manager.submit("user1", valid_trade_details)
        trade_record = manager._get_trade_record(trade_id)
        
        assert trade_record.requester_id == "user1"


class TestAccept:
    """Tests for accept action."""

    def test_accept_transitions_to_approved(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that accept transitions to Approved state."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        
        assert manager.get_trade_state(trade_id) == TradeState.APPROVED

    def test_accept_creates_history_entry(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that accept creates a history entry."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        history = manager.get_trade_history(trade_id)
        
        assert len(history) == 2
        assert history[1].action.value == "Accept"
        assert history[1].user_id == "user2"

    def test_accept_requester_cannot_accept(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that requester cannot accept their own trade."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        with pytest.raises(RequesterCannotApproveError):
            manager.accept("user1", trade_id)

    def test_accept_from_wrong_state_raises_error(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that accepting from wrong state raises error."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)  # Now in Approved state
        
        with pytest.raises(StateTransitionError):
            manager.accept("user2", trade_id)  # Can't accept again


class TestApprove:
    """Tests for approve action (reapproval after update)."""

    def test_approve_after_update(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test approve after an update."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        assert manager.get_trade_state(trade_id) == TradeState.NEEDS_REAPPROVAL
        
        manager.approve("user1", trade_id)
        
        assert manager.get_trade_state(trade_id) == TradeState.APPROVED

    def test_approve_only_requester_can_reapprove(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that only requester can reapprove after update."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        with pytest.raises(UnauthorizedActionError):
            manager.approve("user2", trade_id)


class TestCancel:
    """Tests for cancel action."""

    def test_cancel_from_pending_approval(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test cancelling from PendingApproval state."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.cancel("user2", trade_id)
        
        assert manager.get_trade_state(trade_id) == TradeState.CANCELLED

    def test_cancel_from_approved(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test cancelling from Approved state."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.cancel("user1", trade_id)
        
        assert manager.get_trade_state(trade_id) == TradeState.CANCELLED

    def test_cancel_anyone_can_cancel(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that both requester and approver can cancel."""
        trade_id1 = manager.submit("user1", valid_trade_details)
        manager.cancel("user1", trade_id1)  # Requester cancels
        
        trade_id2 = manager.submit("user1", valid_trade_details)
        manager.cancel("user2", trade_id2)  # Approver cancels
        
        assert manager.get_trade_state(trade_id1) == TradeState.CANCELLED
        assert manager.get_trade_state(trade_id2) == TradeState.CANCELLED


class TestUpdate:
    """Tests for update action."""

    def test_update_changes_trade_data(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that update changes trade data."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        updated_trade = manager.get_current_trade(trade_id)
        assert updated_trade.notional_amount == Decimal("1200000")

    def test_update_creates_new_version(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that update creates a new version."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        version0 = manager.get_trade_at_version(trade_id, 0)
        assert version0.notional_amount == Decimal("1000000")
        
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        version1 = manager.get_trade_at_version(trade_id, 1)
        assert version1.notional_amount == Decimal("1200000")

    def test_update_transitions_to_needs_reapproval(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that update transitions to NeedsReapproval."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        assert manager.get_trade_state(trade_id) == TradeState.NEEDS_REAPPROVAL

    def test_update_requester_cannot_update(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that requester cannot update."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        with pytest.raises(UnauthorizedActionError):
            manager.update("user1", trade_id, {"notional_amount": Decimal("1200000")})

    def test_update_records_changes(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that update records changes in history."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        history = manager.get_trade_history(trade_id)
        update_entry = history[1]
        
        assert update_entry.changes is not None
        assert "notional_amount" in update_entry.changes
        assert update_entry.changes["notional_amount"] == (
            Decimal("1000000"),
            Decimal("1200000"),
        )


class TestSendToExecute:
    """Tests for send_to_execute action."""

    def test_send_to_execute_transitions_state(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that send_to_execute transitions to SentToCounterparty."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.send_to_execute("user2", trade_id)
        
        assert manager.get_trade_state(trade_id) == TradeState.SENT_TO_COUNTERPARTY

    def test_send_to_execute_requester_cannot(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that requester cannot send to execute."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        
        with pytest.raises(UnauthorizedActionError):
            manager.send_to_execute("user1", trade_id)


class TestBook:
    """Tests for book action."""

    def test_book_transitions_to_executed(
        self,
        manager: TradeManager,
        valid_trade_details: dict,
        execution_confirmation: dict,
    ) -> None:
        """Test that book transitions to Executed."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.send_to_execute("user2", trade_id)
        manager.book("user1", trade_id, execution_confirmation)
        
        assert manager.get_trade_state(trade_id) == TradeState.EXECUTED

    def test_book_adds_strike_price(
        self,
        manager: TradeManager,
        valid_trade_details: dict,
        execution_confirmation: dict,
    ) -> None:
        """Test that book adds strike price to trade."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.send_to_execute("user2", trade_id)
        
        trade_before = manager.get_current_trade(trade_id)
        assert trade_before.strike is None
        
        manager.book("user1", trade_id, execution_confirmation)
        
        trade_after = manager.get_current_trade(trade_id)
        assert trade_after.strike == Decimal("1.0850")

    def test_book_creates_new_version(
        self,
        manager: TradeManager,
        valid_trade_details: dict,
        execution_confirmation: dict,
    ) -> None:
        """Test that book creates a new version."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.send_to_execute("user2", trade_id)
        manager.book("user1", trade_id, execution_confirmation)
        
        version1 = manager.get_trade_at_version(trade_id, 1)
        assert version1.strike == Decimal("1.0850")


class TestHistory:
    """Tests for history tracking."""

    def test_get_trade_history(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test getting complete trade history."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.accept("user2", trade_id)
        manager.cancel("user1", trade_id)
        
        history = manager.get_trade_history(trade_id)
        
        assert len(history) == 3
        assert history[0].action.value == "Submit"
        assert history[1].action.value == "Accept"
        assert history[2].action.value == "Cancel"

    def test_history_preserves_chronological_order(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that history entries are in chronological order."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        manager.approve("user1", trade_id)
        
        history = manager.get_trade_history(trade_id)
        
        for i in range(len(history) - 1):
            assert history[i].timestamp <= history[i + 1].timestamp


class TestVersionControl:
    """Tests for version control features."""

    def test_get_trade_at_version(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test getting trade at specific version."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        version0 = manager.get_trade_at_version(trade_id, 0)
        version1 = manager.get_trade_at_version(trade_id, 1)
        
        assert version0.notional_amount == Decimal("1000000")
        assert version1.notional_amount == Decimal("1200000")

    def test_compare_versions(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test comparing two versions."""
        trade_id = manager.submit("user1", valid_trade_details)
        manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
        
        changes = manager.compare_versions(trade_id, 0, 1)
        
        assert "notional_amount" in changes
        assert changes["notional_amount"] == (Decimal("1000000"), Decimal("1200000"))

    def test_invalid_version_raises_error(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that invalid version number raises error."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        with pytest.raises(InvalidVersionError):
            manager.get_trade_at_version(trade_id, 10)


class TestErrorHandling:
    """Tests for error handling."""

    def test_trade_not_found(self, manager: TradeManager) -> None:
        """Test that accessing non-existent trade raises error."""
        with pytest.raises(TradeNotFoundError):
            manager.get_trade_state("INVALID-ID")

    def test_invalid_state_transition(
        self, manager: TradeManager, valid_trade_details: dict
    ) -> None:
        """Test that invalid state transitions raise error."""
        trade_id = manager.submit("user1", valid_trade_details)
        
        # Can't send to execute from PendingApproval
        with pytest.raises(StateTransitionError):
            manager.send_to_execute("user2", trade_id)
