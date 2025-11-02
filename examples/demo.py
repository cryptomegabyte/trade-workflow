"""Demonstration script showing all three required scenarios.

This script demonstrates the complete trade approval workflow system
with the three scenarios specified in the requirements.
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from src.trade_manager import TradeManager


def print_separator(title: str = "") -> None:
    """Print a visual separator."""
    if title:
        print(f"\n{'=' * 80}")
        print(f"  {title}")
        print(f"{'=' * 80}\n")
    else:
        print("-" * 80)


def print_history(manager: TradeManager, trade_id: str) -> None:
    """Print the complete history of a trade."""
    history = manager.get_trade_history(trade_id)
    print(f"\nTrade History for {trade_id}:")
    print(f"{'Timestamp':<25} {'User':<10} {'Action':<15} {'From State':<20} {'To State':<20}")
    print("-" * 90)
    for entry in history:
        timestamp = entry.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        print(
            f"{timestamp:<25} {entry.user_id:<10} {entry.action.value:<15} "
            f"{entry.from_state.value:<20} {entry.to_state.value:<20}"
        )
        if entry.changes:
            print(f"  Changes: {entry.changes}")


def scenario_1_simple_approval_flow() -> None:
    """Demonstrate Scenario 1: Simple approval flow.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 accepts trade (PendingApproval → Approved)
    3. User2 sends to execute (Approved → SentToCounterparty)
    4. User1 books trade (SentToCounterparty → Executed)
    """
    print_separator("SCENARIO 1: Simple Approval Flow")
    
    manager = TradeManager()
    
    # Prepare trade details
    trade_details = {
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
    
    # Step 1: User1 submits trade
    print("Step 1: User1 submits trade")
    trade_id = manager.submit("user1", trade_details)
    print(f"✓ Trade submitted: {trade_id}")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Step 2: User2 accepts trade
    print("\nStep 2: User2 accepts trade")
    manager.accept("user2", trade_id)
    print(f"✓ Trade accepted by User2")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Step 3: User2 sends to execute
    print("\nStep 3: User2 sends to execute")
    manager.send_to_execute("user2", trade_id)
    print(f"✓ Trade sent to counterparty by User2")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Step 4: User1 books trade
    print("\nStep 4: User1 books trade")
    execution_confirmation = {
        "execution_time": datetime.now(timezone.utc),
        "strike": Decimal("1.0850"),
        "confirmation_id": "EXEC-12345",
    }
    manager.book("user1", trade_id, execution_confirmation)
    print(f"✓ Trade booked by User1")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Show final trade details
    final_trade = manager.get_current_trade(trade_id)
    print(f"\nFinal Trade Details:")
    print(f"  Notional: {final_trade.notional_currency} {final_trade.notional_amount:,.2f}")
    print(f"  Strike: {final_trade.strike}")
    print(f"  Direction: {final_trade.direction.value}")
    
    # Show complete history
    print_history(manager, trade_id)
    
    print("\n✅ Scenario 1 completed successfully!")


def scenario_2_update_requiring_reapproval() -> None:
    """Demonstrate Scenario 2: Update requiring reapproval.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 updates notional amount (PendingApproval → NeedsReapproval)
    3. User1 reapproves (NeedsReapproval → Approved)
    """
    print_separator("SCENARIO 2: Update Requiring Reapproval")
    
    manager = TradeManager()
    
    # Prepare trade details
    trade_details = {
        "trading_entity": "Morgan Stanley",
        "counterparty": "Deutsche Bank",
        "direction": "Sell",
        "style": "Forward",
        "notional_currency": "EUR",
        "notional_amount": Decimal("500000"),
        "underlying": ["EUR", "GBP"],
        "trade_date": date(2025, 11, 5),
        "value_date": date(2025, 11, 20),
        "delivery_date": date(2025, 12, 5),
    }
    
    # Step 1: User1 submits trade
    print("Step 1: User1 submits trade")
    trade_id = manager.submit("user1", trade_details)
    print(f"✓ Trade submitted: {trade_id}")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    initial_trade = manager.get_current_trade(trade_id)
    print(f"  Initial notional: EUR {initial_trade.notional_amount:,.2f}")
    
    # Step 2: User2 updates notional amount
    print("\nStep 2: User2 updates notional amount")
    manager.update("user2", trade_id, {"notional_amount": Decimal("750000")})
    print(f"✓ Trade updated by User2")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    updated_trade = manager.get_current_trade(trade_id)
    print(f"  Updated notional: EUR {updated_trade.notional_amount:,.2f}")
    
    # Show version comparison
    print("\nVersion Comparison:")
    changes = manager.compare_versions(trade_id, 0, 1)
    for field, (old_val, new_val) in changes.items():
        print(f"  {field}: {old_val} → {new_val}")
    
    # Step 3: User1 reapproves
    print("\nStep 3: User1 reapproves the updated trade")
    manager.approve("user1", trade_id)
    print(f"✓ Trade reapproved by User1 (original requester)")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Show complete history
    print_history(manager, trade_id)
    
    print("\n✅ Scenario 2 completed successfully!")


def scenario_3_cancellation() -> None:
    """Demonstrate Scenario 3: Cancellation.
    
    1. User1 submits trade (Draft → PendingApproval)
    2. User2 cancels (PendingApproval → Cancelled)
    """
    print_separator("SCENARIO 3: Cancellation")
    
    manager = TradeManager()
    
    # Prepare trade details
    trade_details = {
        "trading_entity": "Citibank",
        "counterparty": "HSBC",
        "direction": "Buy",
        "style": "Forward",
        "notional_currency": "GBP",
        "notional_amount": Decimal("800000"),
        "underlying": ["GBP", "USD"],
        "trade_date": date(2025, 11, 10),
        "value_date": date(2025, 11, 25),
        "delivery_date": date(2025, 12, 10),
    }
    
    # Step 1: User1 submits trade
    print("Step 1: User1 submits trade")
    trade_id = manager.submit("user1", trade_details)
    print(f"✓ Trade submitted: {trade_id}")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    trade = manager.get_current_trade(trade_id)
    print(f"  Notional: {trade.notional_currency} {trade.notional_amount:,.2f}")
    
    # Step 2: User2 cancels
    print("\nStep 2: User2 cancels the trade")
    manager.cancel("user2", trade_id)
    print(f"✓ Trade cancelled by User2")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Show complete history
    print_history(manager, trade_id)
    
    print("\n✅ Scenario 3 completed successfully!")


def demonstrate_additional_features() -> None:
    """Demonstrate additional features like authorization and validation."""
    print_separator("ADDITIONAL FEATURES DEMONSTRATION")
    
    manager = TradeManager()
    
    trade_details = {
        "trading_entity": "Bank of America",
        "counterparty": "Barclays",
        "direction": "Buy",
        "style": "Forward",
        "notional_currency": "CHF",
        "notional_amount": Decimal("1500000"),
        "underlying": ["CHF", "EUR"],
        "trade_date": date(2025, 11, 15),
        "value_date": date(2025, 11, 30),
        "delivery_date": date(2025, 12, 15),
    }
    
    # Submit a trade
    trade_id = manager.submit("trader1", trade_details)
    print(f"Trade submitted: {trade_id}")
    
    # Demonstrate authorization: requester cannot accept their own trade
    print("\n1. Authorization Check: Requester cannot accept their own trade")
    try:
        manager.accept("trader1", trade_id)
        print("  ❌ ERROR: This should have failed!")
    except Exception as e:
        print(f"  ✓ Correctly prevented: {type(e).__name__}")
        print(f"    Message: {str(e)}")
    
    # Approver can accept
    print("\n2. Approver accepts the trade")
    manager.accept("approver1", trade_id)
    print(f"  ✓ Trade accepted by approver1")
    print(f"  State: {manager.get_trade_state(trade_id).value}")
    
    # Demonstrate state validation: can't accept an already approved trade
    print("\n3. State Validation: Cannot accept already approved trade")
    try:
        manager.accept("approver2", trade_id)
        print("  ❌ ERROR: This should have failed!")
    except Exception as e:
        print(f"  ✓ Correctly prevented: {type(e).__name__}")
        print(f"    Message: {str(e)}")
    
    print("\n✅ Additional features demonstration completed!")


def main() -> None:
    """Run all demonstration scenarios."""
    print("\n" + "=" * 80)
    print("  TRADE APPROVAL WORKFLOW SYSTEM - DEMONSTRATION")
    print("=" * 80)
    
    # Run the three required scenarios
    scenario_1_simple_approval_flow()
    scenario_2_update_requiring_reapproval()
    scenario_3_cancellation()
    
    # Demonstrate additional features
    demonstrate_additional_features()
    
    # Summary
    print_separator("DEMONSTRATION COMPLETE")
    print("All scenarios executed successfully!")
    print("\nThe system demonstrates:")
    print("  ✓ Complete state machine workflow (7 states)")
    print("  ✓ Authorization enforcement (requester vs approver)")
    print("  ✓ Validation rules (dates, currencies, business logic)")
    print("  ✓ Complete audit trail with timestamps")
    print("  ✓ Version control and comparison")
    print("  ✓ Error handling and state validation")
    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    main()
