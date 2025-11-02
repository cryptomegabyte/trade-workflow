# User Guide

Comprehensive guide to using the Trade Approval Workflow System.

## Table of Contents

- [Overview](#overview)
- [Trade Lifecycle](#trade-lifecycle)
- [Authorization Model](#authorization-model)
- [Working with Trades](#working-with-trades)
- [Complete Scenarios](#complete-scenarios)
- [Validation Rules](#validation-rules)
- [Error Handling](#error-handling)

---

## Overview

The Trade Approval Workflow System manages forward contract workflows with:

- **State Machine**: 7 states tracking trade lifecycle
- **Authorization**: Role-based access control (requester vs approver)
- **Validation**: Business rule enforcement
- **Audit Trail**: Complete history of all actions
- **Version Control**: Track changes across updates

### Key Concepts

**Trade**: A forward contract with details like trading entities, currencies, amounts, and dates

**Requester**: The user who initially submits a trade

**Approver**: Any user who is not the requester (can accept, update, send to execute)

**Terminal State**: A final state where no further actions are allowed (Executed, Cancelled)

---

## Trade Lifecycle

### State Diagram

```
Draft
  │
  │ submit()
  ↓
PendingApproval ←─────────┐
  │                        │
  │ accept()               │ update()
  ↓                        │
Approved                   │
  │                        │
  │ send_to_execute()      │
  ↓                        │
SentToCounterparty         │
  │                        │
  │ book()          NeedsReapproval
  ↓                        ↑
Executed                   │
                           │ approve()
                           └─────────┘

(cancel() can transition to Cancelled from any non-terminal state)
```

### States

1. **Draft**: Initial state (not used in API)
2. **PendingApproval**: Awaiting approval after submission
3. **NeedsReapproval**: Requires re-approval after update
4. **Approved**: Ready to be sent to counterparty
5. **SentToCounterparty**: Awaiting execution
6. **Executed**: Trade booked with strike price (terminal)
7. **Cancelled**: Trade cancelled (terminal)

### Actions

1. **Submit**: Create new trade → PendingApproval
2. **Accept**: Approve trade → Approved
3. **Approve**: Re-approve after update → Approved
4. **Cancel**: Cancel trade → Cancelled
5. **Update**: Modify trade → NeedsReapproval
6. **SendToExecute**: Send to counterparty → SentToCounterparty
7. **Book**: Record execution → Executed

---

## Authorization Model

### Roles

The system uses a dynamic authorization model:

- **Requester**: The user who submitted the trade
- **Approver**: Any user who is NOT the requester

### Authorization Matrix

| Action           | Requester | Approver | Notes                                    |
|------------------|-----------|----------|------------------------------------------|
| submit           | ✅        | ✅       | Becomes requester after submission       |
| accept           | ❌        | ✅       | Cannot approve own trade                 |
| approve          | ✅        | ❌       | Only requester can reapprove after update|
| cancel           | ✅        | ✅       | Anyone can cancel                        |
| update           | ❌        | ✅       | Only approvers can update                |
| send_to_execute  | ❌        | ✅       | Only approvers can send                  |
| book             | ✅        | ✅       | Anyone can book                          |

### Key Rules

1. **Requester cannot accept their own trade** - prevents self-approval
2. **Only approvers can update** - ensures oversight
3. **Only requester can reapprove** - validates changes made by approver
4. **Anyone can cancel or book** - operational flexibility

---

## Working with Trades

### Creating a Trade

```python
from src.trade_manager import TradeManager
from datetime import date
from decimal import Decimal

manager = TradeManager()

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
    "delivery_date": date(2025, 12, 1)
}

trade_id = manager.submit("trader1", trade_details)
```

### Approving a Trade

```python
# Different user must approve
manager.accept("approver1", trade_id)

# Check new state
state = manager.get_trade_state(trade_id)
print(state)  # TradeState.APPROVED
```

### Updating a Trade

When an approver updates a trade, it requires re-approval from the original requester:

```python
# Approver updates notional amount
manager.update(
    user_id="approver1",
    trade_id=trade_id,
    updated_details={"notional_amount": Decimal("1200000")}
)

# State is now NEEDS_REAPPROVAL

# Original requester must reapprove
manager.approve("trader1", trade_id)

# State is now APPROVED again
```

### Sending to Counterparty

```python
# Only approvers can send
manager.send_to_execute("approver1", trade_id)

# State is now SENT_TO_COUNTERPARTY
```

### Booking Execution

```python
from datetime import datetime, timezone

# Book with execution details
manager.book(
    user_id="trader1",
    trade_id=trade_id,
    confirmation={
        "execution_time": datetime.now(timezone.utc),
        "strike": Decimal("1.0850"),
        "confirmation_id": "EXEC-12345"
    }
)

# State is now EXECUTED (terminal)
```

### Cancelling a Trade

```python
# Can cancel from any non-terminal state
manager.cancel("trader1", trade_id)

# State is now CANCELLED (terminal)
```

### Viewing History

```python
history = manager.get_trade_history(trade_id)

for entry in history:
    print(f"{entry.timestamp}: {entry.action.value} by {entry.user_id}")
    print(f"  {entry.from_state.value} → {entry.to_state.value}")
    if entry.changes:
        print(f"  Changes: {entry.changes}")
```

### Comparing Versions

```python
# After an update
changes = manager.compare_versions(trade_id, 0, 1)

for field, (old_value, new_value) in changes.items():
    print(f"{field}: {old_value} → {new_value}")
```

---

## Complete Scenarios

### Scenario 1: Simple Approval Flow

Requester submits → Approver accepts → Approver sends → Anyone books

```python
from src.trade_manager import TradeManager
from datetime import date, datetime, timezone
from decimal import Decimal

manager = TradeManager()

# 1. Trader submits
trade_id = manager.submit("trader1", {
    "trading_entity": "Goldman Sachs",
    "counterparty": "JP Morgan",
    "direction": "Buy",
    "style": "Forward",
    "notional_currency": "USD",
    "notional_amount": Decimal("1000000"),
    "underlying": ["USD", "EUR"],
    "trade_date": date(2025, 11, 1),
    "value_date": date(2025, 11, 15),
    "delivery_date": date(2025, 12, 1)
})
# State: PENDING_APPROVAL

# 2. Approver accepts
manager.accept("approver1", trade_id)
# State: APPROVED

# 3. Approver sends to execute
manager.send_to_execute("approver1", trade_id)
# State: SENT_TO_COUNTERPARTY

# 4. Book execution
manager.book("trader1", trade_id, {
    "execution_time": datetime.now(timezone.utc),
    "strike": Decimal("1.0850"),
    "confirmation_id": "EXEC-12345"
})
# State: EXECUTED (terminal)
```

### Scenario 2: Approval with Update

Requester submits → Approver updates → Requester reapproves → Complete

```python
manager = TradeManager()

# 1. Trader submits
trade_id = manager.submit("trader1", {
    "trading_entity": "Goldman Sachs",
    "counterparty": "Morgan Stanley",
    "direction": "Sell",
    "style": "Forward",
    "notional_currency": "EUR",
    "notional_amount": Decimal("500000"),
    "underlying": ["EUR", "GBP"],
    "trade_date": date(2025, 10, 1),
    "value_date": date(2025, 10, 15),
    "delivery_date": date(2025, 11, 1)
})
# State: PENDING_APPROVAL

# 2. Approver updates notional amount
manager.update(
    user_id="approver1",
    trade_id=trade_id,
    updated_details={"notional_amount": Decimal("600000")}
)
# State: NEEDS_REAPPROVAL

# 3. Original requester reapproves
manager.approve("trader1", trade_id)
# State: APPROVED

# 4. Continue to execution
manager.send_to_execute("approver1", trade_id)
manager.book("trader1", trade_id, {
    "execution_time": datetime.now(timezone.utc),
    "strike": Decimal("0.8750"),
    "confirmation_id": "EXEC-67890"
})
# State: EXECUTED
```

### Scenario 3: Cancellation

Trade can be cancelled at any point before terminal state

```python
manager = TradeManager()

# 1. Submit trade
trade_id = manager.submit("trader1", {
    "trading_entity": "Citigroup",
    "counterparty": "Barclays",
    "direction": "Buy",
    "style": "Forward",
    "notional_currency": "GBP",
    "notional_amount": Decimal("750000"),
    "underlying": ["GBP", "USD"],
    "trade_date": date(2025, 9, 1),
    "value_date": date(2025, 9, 15),
    "delivery_date": date(2025, 10, 1)
})
# State: PENDING_APPROVAL

# 2. Accept
manager.accept("approver1", trade_id)
# State: APPROVED

# 3. Cancel before sending
manager.cancel("trader1", trade_id)
# State: CANCELLED (terminal)
```

---

## Validation Rules

### Currency Validation

- Must be 3-letter uppercase ISO 4217 codes
- Valid examples: USD, EUR, GBP, JPY, CHF, AUD, CAD
- Invalid examples: usd, US, DOLLAR, XXX

```python
# ✅ Valid
notional_currency = "USD"
underlying = ["USD", "EUR"]

# ❌ Invalid
notional_currency = "dollar"  # InvalidCurrencyError
underlying = ["US", "EU"]     # InvalidCurrencyError
```

### Date Validation

Dates must be properly ordered:

```
trade_date ≤ value_date ≤ delivery_date
```

```python
# ✅ Valid
trade_date = date(2025, 11, 1)
value_date = date(2025, 11, 15)
delivery_date = date(2025, 12, 1)

# ❌ Invalid
trade_date = date(2025, 11, 15)
value_date = date(2025, 11, 1)   # InvalidDateOrderError
delivery_date = date(2025, 12, 1)
```

### Underlying Validation

Notional currency must be in the underlying list:

```python
# ✅ Valid
notional_currency = "USD"
underlying = ["USD", "EUR"]

# ❌ Invalid
notional_currency = "GBP"
underlying = ["USD", "EUR"]  # InvalidUnderlyingError
```

### Amount Validation

- Must use Decimal type (not float)
- Must be positive

```python
from decimal import Decimal

# ✅ Valid
notional_amount = Decimal("1000000")

# ❌ Invalid
notional_amount = 1000000.0  # Use Decimal
notional_amount = Decimal("-100")  # Must be positive
```

---

## Error Handling

### Common Error Patterns

#### 1. Authorization Errors

```python
from src.exceptions import RequesterCannotApproveError, UnauthorizedActionError

try:
    # Requester trying to accept own trade
    manager.accept("trader1", trade_id)
except RequesterCannotApproveError as e:
    print(f"Cannot self-approve: {e}")

try:
    # Requester trying to update
    manager.update("trader1", trade_id, {...})
except UnauthorizedActionError as e:
    print(f"Not authorized: {e}")
```

#### 2. State Transition Errors

```python
from src.exceptions import InvalidStateTransitionError, TerminalStateError

try:
    # Trying to accept already approved trade
    manager.accept("approver1", trade_id)
except InvalidStateTransitionError as e:
    print(f"Invalid state: {e}")

try:
    # Trying to cancel already executed trade
    manager.cancel("trader1", trade_id)
except TerminalStateError as e:
    print(f"Trade is terminal: {e}")
```

#### 3. Validation Errors

```python
from src.exceptions import InvalidCurrencyError, InvalidDateOrderError

try:
    manager.submit("trader1", {
        "notional_currency": "XXX",  # Invalid
        ...
    })
except InvalidCurrencyError as e:
    print(f"Invalid currency: {e}")

try:
    manager.submit("trader1", {
        "trade_date": date(2025, 12, 1),
        "value_date": date(2025, 11, 1),  # Before trade date
        ...
    })
except InvalidDateOrderError as e:
    print(f"Invalid date order: {e}")
```

### Best Practice: Comprehensive Error Handling

```python
from src.exceptions import (
    ValidationError,
    StateTransitionError,
    AuthorizationError,
    TradeNotFoundError
)

def safe_accept_trade(manager, user_id, trade_id):
    """Safely accept a trade with comprehensive error handling."""
    try:
        manager.accept(user_id, trade_id)
        return True, "Trade accepted successfully"
    
    except TradeNotFoundError:
        return False, "Trade not found"
    
    except AuthorizationError as e:
        return False, f"Not authorized: {e}"
    
    except StateTransitionError as e:
        return False, f"Cannot accept in current state: {e}"
    
    except ValidationError as e:
        return False, f"Validation failed: {e}"
    
    except Exception as e:
        return False, f"Unexpected error: {e}"

# Usage
success, message = safe_accept_trade(manager, "approver1", trade_id)
print(message)
```

---

## Tips and Best Practices

### 1. Always Use Decimal for Money

```python
from decimal import Decimal

# ✅ Correct
amount = Decimal("1000000.50")

# ❌ Wrong - float precision issues
amount = 1000000.50
```

### 2. Store Requester ID

If you need to know who submitted a trade:

```python
# The requester is stored in the trade record
trade = manager.get_current_trade(trade_id)
requester_id = trade.requester  # User who submitted
```

### 3. Check State Before Actions

```python
state = manager.get_trade_state(trade_id)

if state == TradeState.PENDING_APPROVAL:
    # Can accept or update
    pass
elif state == TradeState.APPROVED:
    # Can send to execute
    pass
elif state.is_terminal():
    # Cannot perform any more actions
    pass
```

### 4. Use History for Auditing

```python
# Find who approved
history = manager.get_trade_history(trade_id)
for entry in history:
    if entry.action == ActionType.ACCEPT:
        print(f"Approved by: {entry.user_id} at {entry.timestamp}")

# Check if trade was updated
updates = [e for e in history if e.action == ActionType.UPDATE]
print(f"Trade updated {len(updates)} times")
```

### 5. Compare Versions After Updates

```python
# After an update
changes = manager.compare_versions(trade_id, 0, 1)

if changes:
    print("Trade was modified:")
    for field, (old, new) in changes.items():
        print(f"  {field}: {old} → {new}")
```

### 6. Handle Partial Updates

```python
# Only update specific fields
manager.update(
    user_id="approver1",
    trade_id=trade_id,
    updated_details={
        "notional_amount": Decimal("1200000")
        # Other fields remain unchanged
    }
)
```

---

## Troubleshooting

### Problem: RequesterCannotApproveError

**Cause**: User trying to accept a trade they submitted

**Solution**: Use a different user ID for acceptance

```python
# ❌ Wrong
trade_id = manager.submit("trader1", {...})
manager.accept("trader1", trade_id)  # Error!

# ✅ Correct
trade_id = manager.submit("trader1", {...})
manager.accept("approver1", trade_id)  # Different user
```

### Problem: InvalidStateTransitionError

**Cause**: Attempting action from wrong state

**Solution**: Check current state and follow valid transitions

```python
state = manager.get_trade_state(trade_id)
print(f"Current state: {state.value}")

# Only send_to_execute from APPROVED state
if state == TradeState.APPROVED:
    manager.send_to_execute("approver1", trade_id)
```

### Problem: InvalidCurrencyError

**Cause**: Invalid ISO 4217 currency code

**Solution**: Use valid 3-letter uppercase codes

```python
# Valid ISO 4217 codes
valid_codes = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "CAD"]

# Ensure uppercase
currency = user_input.upper()
```

### Problem: TerminalStateError

**Cause**: Trying to modify executed or cancelled trade

**Solution**: Check if state is terminal before attempting actions

```python
state = manager.get_trade_state(trade_id)

if state.is_terminal():
    print("Trade is in terminal state, no actions allowed")
else:
    # Proceed with action
    manager.cancel("trader1", trade_id)
```

---

## Integration Examples

### With a REST API

```python
from fastapi import FastAPI, HTTPException
from src.trade_manager import TradeManager
from src.exceptions import TradeWorkflowException

app = FastAPI()
manager = TradeManager()

@app.post("/trades")
def create_trade(user_id: str, trade_data: dict):
    try:
        trade_id = manager.submit(user_id, trade_data)
        return {"trade_id": trade_id, "status": "success"}
    except TradeWorkflowException as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/trades/{trade_id}/accept")
def accept_trade(trade_id: str, user_id: str):
    try:
        manager.accept(user_id, trade_id)
        return {"status": "accepted"}
    except TradeWorkflowException as e:
        raise HTTPException(status_code=400, detail=str(e))
```

### With Database Persistence

```python
import json
from src.trade_manager import TradeManager

class PersistentTradeManager(TradeManager):
    def __init__(self, db_connection):
        super().__init__()
        self.db = db_connection
        self._load_from_db()
    
    def _load_from_db(self):
        """Load trades from database."""
        records = self.db.query("SELECT * FROM trades")
        for record in records:
            self._trades[record.trade_id] = json.loads(record.data)
    
    def _save_to_db(self, trade_id):
        """Save trade to database."""
        data = json.dumps(self._trades[trade_id])
        self.db.execute(
            "INSERT OR REPLACE INTO trades (trade_id, data) VALUES (?, ?)",
            (trade_id, data)
        )
```

---

## Next Steps

- Review the [API Reference](API.md) for detailed method documentation
- See [ARCHITECTURE.md](ARCHITECTURE.md) for design decisions
- Check [QUICKSTART.md](../QUICKSTART.md) for quick setup
- Run `python examples/demo.py` for interactive examples
