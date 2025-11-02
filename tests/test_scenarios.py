"""Integration tests for the three required scenarios."""

from datetime import date
from decimal import Decimal

import pytest

from src.enums import TradeState
from src.trade_manager import TradeManager


@pytest.fixture
def manager() -> TradeManager:
    """Create a fresh TradeManager for each test."""
    return TradeManager()


@pytest.fixture
def valid_trade_details() -> dict:
    """Create valid trade details."""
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
    """Create execution confirmation."""
    from datetime import datetime, timezone
    
    return {
        "execution_time": datetime.now(timezone.utc),
        "strike": Decimal("1.0850"),
        "confirmation_id": "EXEC-12345",
    }


def test_scenario_1_simple_approval_flow(
    manager: TradeManager,
    valid_trade_details: dict,
    execution_confirmation: dict,
) -> None:
    """Test Scenario 1: Simple approval flow.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 accepts trade (PendingApproval → Approved)
    3. User2 sends to execute (Approved → SentToCounterparty)
    4. User1 books trade (SentToCounterparty → Executed)
    """
    # Step 1: User1 submits trade
    trade_id = manager.submit("user1", valid_trade_details)
    assert manager.get_trade_state(trade_id) == TradeState.PENDING_APPROVAL
    
    # Step 2: User2 accepts trade
    manager.accept("user2", trade_id)
    assert manager.get_trade_state(trade_id) == TradeState.APPROVED
    
    # Step 3: User2 sends to execute
    manager.send_to_execute("user2", trade_id)
    assert manager.get_trade_state(trade_id) == TradeState.SENT_TO_COUNTERPARTY
    
    # Step 4: User1 books trade
    manager.book("user1", trade_id, execution_confirmation)
    assert manager.get_trade_state(trade_id) == TradeState.EXECUTED
    
    # Verify history
    history = manager.get_trade_history(trade_id)
    assert len(history) == 4
    assert history[0].action.value == "Submit"
    assert history[0].user_id == "user1"
    assert history[1].action.value == "Accept"
    assert history[1].user_id == "user2"
    assert history[2].action.value == "SendToExecute"
    assert history[2].user_id == "user2"
    assert history[3].action.value == "Book"
    assert history[3].user_id == "user1"
    
    # Verify final trade has strike price
    final_trade = manager.get_current_trade(trade_id)
    assert final_trade.strike == Decimal("1.0850")


def test_scenario_2_update_requiring_reapproval(
    manager: TradeManager, valid_trade_details: dict
) -> None:
    """Test Scenario 2: Update requiring reapproval.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 updates notional amount (PendingApproval → NeedsReapproval)
    3. User1 reapproves (NeedsReapproval → Approved)
    """
    # Step 1: User1 submits trade
    trade_id = manager.submit("user1", valid_trade_details)
    assert manager.get_trade_state(trade_id) == TradeState.PENDING_APPROVAL
    
    # Verify initial notional amount
    initial_trade = manager.get_current_trade(trade_id)
    assert initial_trade.notional_amount == Decimal("1000000")
    
    # Step 2: User2 updates notional amount
    manager.update("user2", trade_id, {"notional_amount": Decimal("1200000")})
    assert manager.get_trade_state(trade_id) == TradeState.NEEDS_REAPPROVAL
    
    # Verify updated notional amount
    updated_trade = manager.get_current_trade(trade_id)
    assert updated_trade.notional_amount == Decimal("1200000")
    
    # Step 3: User1 reapproves
    manager.approve("user1", trade_id)
    assert manager.get_trade_state(trade_id) == TradeState.APPROVED
    
    # Verify history
    history = manager.get_trade_history(trade_id)
    assert len(history) == 3
    assert history[0].action.value == "Submit"
    assert history[1].action.value == "Update"
    assert history[1].user_id == "user2"
    assert history[2].action.value == "Approve"
    assert history[2].user_id == "user1"
    
    # Verify version history
    version0 = manager.get_trade_at_version(trade_id, 0)
    version1 = manager.get_trade_at_version(trade_id, 1)
    assert version0.notional_amount == Decimal("1000000")
    assert version1.notional_amount == Decimal("1200000")
    
    # Verify version comparison
    changes = manager.compare_versions(trade_id, 0, 1)
    assert "notional_amount" in changes
    assert changes["notional_amount"] == (Decimal("1000000"), Decimal("1200000"))


def test_scenario_3_cancellation(
    manager: TradeManager, valid_trade_details: dict
) -> None:
    """Test Scenario 3: Cancellation.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 cancels (PendingApproval → Cancelled)
    """
    # Step 1: User1 submits trade
    trade_id = manager.submit("user1", valid_trade_details)
    assert manager.get_trade_state(trade_id) == TradeState.PENDING_APPROVAL
    
    # Step 2: User2 cancels
    manager.cancel("user2", trade_id)
    assert manager.get_trade_state(trade_id) == TradeState.CANCELLED
    
    # Verify history
    history = manager.get_trade_history(trade_id)
    assert len(history) == 2
    assert history[0].action.value == "Submit"
    assert history[0].user_id == "user1"
    assert history[1].action.value == "Cancel"
    assert history[1].user_id == "user2"


def test_all_three_scenarios_sequential(
    manager: TradeManager,
    valid_trade_details: dict,
    execution_confirmation: dict,
) -> None:
    """Test all three scenarios running sequentially to ensure isolation."""
    # Scenario 1
    trade_id1 = manager.submit("user1", valid_trade_details)
    manager.accept("user2", trade_id1)
    manager.send_to_execute("user2", trade_id1)
    manager.book("user1", trade_id1, execution_confirmation)
    assert manager.get_trade_state(trade_id1) == TradeState.EXECUTED
    
    # Scenario 2
    trade_id2 = manager.submit("user1", valid_trade_details)
    manager.update("user2", trade_id2, {"notional_amount": Decimal("1200000")})
    manager.approve("user1", trade_id2)
    assert manager.get_trade_state(trade_id2) == TradeState.APPROVED
    
    # Scenario 3
    trade_id3 = manager.submit("user1", valid_trade_details)
    manager.cancel("user2", trade_id3)
    assert manager.get_trade_state(trade_id3) == TradeState.CANCELLED
    
    # Verify all trades are independent
    assert trade_id1 != trade_id2 != trade_id3
    assert len(manager.get_trade_history(trade_id1)) == 4
    assert len(manager.get_trade_history(trade_id2)) == 3
    assert len(manager.get_trade_history(trade_id3)) == 2
