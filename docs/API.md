# API Reference

Complete reference for the Trade Approval Workflow System API.

## Table of Contents

- [TradeManager](#trademanager)
- [Trade Lifecycle Actions](#trade-lifecycle-actions)
- [History & Auditing](#history--auditing)
- [Data Models](#data-models)
- [Exceptions](#exceptions)

---

## TradeManager

The main entry point for all trade workflow operations.

### Constructor

```python
from src.trade_manager import TradeManager

manager = TradeManager()
```

Creates a new in-memory trade management system with empty storage.

---

## Trade Lifecycle Actions

### submit

```python
def submit(user_id: str, trade_details: dict) -> str
```

Creates a new trade and transitions from Draft → PendingApproval.

**Parameters:**
- `user_id` (str): User submitting the trade (becomes the requester)
- `trade_details` (dict): Dictionary containing all required trade fields

**Returns:**
- `str`: Unique trade ID (format: "TRD-XXXXXXXX")

**Raises:**
- `ValidationError`: If trade data is invalid
- `InvalidCurrencyError`: If currency code is not ISO 4217
- `InvalidDateOrderError`: If dates are not properly ordered
- `InvalidUnderlyingError`: If notional currency not in underlying

**Example:**

```python
from datetime import date
from decimal import Decimal

trade_id = manager.submit(
    user_id="trader1",
    trade_details={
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
)
print(f"Trade submitted: {trade_id}")
```

---

### accept

```python
def accept(user_id: str, trade_id: str) -> None
```

Approves a trade: PendingApproval → Approved.

**Authorization:** Only approvers (not the requester) can accept.

**Parameters:**
- `user_id` (str): User accepting the trade (must not be requester)
- `trade_id` (str): The trade identifier

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `RequesterCannotApproveError`: If requester tries to accept their own trade
- `InvalidStateTransitionError`: If trade not in PendingApproval state

**Example:**

```python
try:
    manager.accept("approver1", trade_id)
    print("Trade accepted")
except RequesterCannotApproveError as e:
    print(f"Authorization failed: {e}")
```

---

### approve

```python
def approve(user_id: str, trade_id: str) -> None
```

Reapproves an updated trade: NeedsReapproval → Approved.

After an approver updates a trade, the original requester must reapprove it.

**Authorization:** Only the original requester can reapprove.

**Parameters:**
- `user_id` (str): User reapproving (must be original requester)
- `trade_id` (str): The trade identifier

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `UnauthorizedActionError`: If user is not the original requester
- `InvalidStateTransitionError`: If trade not in NeedsReapproval state

**Example:**

```python
# After an update by approver
manager.approve("trader1", trade_id)  # Original requester reapproves
```

---

### cancel

```python
def cancel(user_id: str, trade_id: str) -> None
```

Cancels a trade from any non-terminal state → Cancelled.

**Authorization:** Both requesters and approvers can cancel.

**Parameters:**
- `user_id` (str): User cancelling the trade
- `trade_id` (str): The trade identifier

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `TerminalStateError`: If trade is already in a terminal state

**Example:**

```python
manager.cancel("trader1", trade_id)
print(f"Trade {trade_id} cancelled")
```

---

### update

```python
def update(user_id: str, trade_id: str, updated_details: dict) -> None
```

Updates trade details: PendingApproval → NeedsReapproval.

**Authorization:** Only approvers (not the requester) can update.

**Parameters:**
- `user_id` (str): User updating the trade (must be an approver)
- `trade_id` (str): The trade identifier
- `updated_details` (dict): Dictionary with fields to update

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `UnauthorizedActionError`: If user is the requester
- `ValidationError`: If updated data is invalid
- `InvalidStateTransitionError`: If trade not in PendingApproval state

**Example:**

```python
# Update notional amount
manager.update(
    user_id="approver1",
    trade_id=trade_id,
    updated_details={"notional_amount": Decimal("1200000")}
)

# Compare versions to see what changed
changes = manager.compare_versions(trade_id, 0, 1)
print(f"Changes: {changes}")
```

---

### send_to_execute

```python
def send_to_execute(user_id: str, trade_id: str) -> None
```

Sends trade to counterparty: Approved → SentToCounterparty.

**Authorization:** Only approvers can send to execute.

**Parameters:**
- `user_id` (str): User sending to execute (must be an approver)
- `trade_id` (str): The trade identifier

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `UnauthorizedActionError`: If user is the requester
- `InvalidStateTransitionError`: If trade not in Approved state

**Example:**

```python
manager.send_to_execute("approver1", trade_id)
print(f"Trade {trade_id} sent to counterparty")
```

---

### book

```python
def book(user_id: str, trade_id: str, confirmation: dict) -> None
```

Books executed trade with strike price: SentToCounterparty → Executed.

**Authorization:** Both requesters and approvers can book.

**Parameters:**
- `user_id` (str): User booking the trade
- `trade_id` (str): The trade identifier
- `confirmation` (dict): Execution confirmation details
  - `execution_time` (datetime): When trade was executed
  - `strike` (Decimal): Executed strike price
  - `confirmation_id` (str): Confirmation identifier

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `ValidationError`: If confirmation data is invalid
- `InvalidStateTransitionError`: If trade not in SentToCounterparty state

**Example:**

```python
from datetime import datetime, timezone

manager.book(
    user_id="trader1",
    trade_id=trade_id,
    confirmation={
        "execution_time": datetime.now(timezone.utc),
        "strike": Decimal("1.0850"),
        "confirmation_id": "EXEC-12345"
    }
)

# Trade now has strike price
trade = manager.get_current_trade(trade_id)
print(f"Strike: {trade.strike}")
```

---

## History & Auditing

### get_trade_history

```python
def get_trade_history(trade_id: str) -> list[HistoryEntry]
```

Returns complete audit trail for a trade in chronological order.

**Parameters:**
- `trade_id` (str): The trade identifier

**Returns:**
- `list[HistoryEntry]`: List of history entries

**Raises:**
- `TradeNotFoundError`: If trade does not exist

**HistoryEntry fields:**
- `timestamp` (datetime): When action occurred (UTC)
- `user_id` (str): Who performed the action
- `action` (ActionType): What action was performed
- `from_state` (TradeState): State before transition
- `to_state` (TradeState): State after transition
- `version` (int): Trade version after action
- `changes` (dict | None): Field changes for updates

**Example:**

```python
history = manager.get_trade_history(trade_id)

print("Trade History:")
for entry in history:
    print(f"{entry.timestamp}: {entry.action.value} by {entry.user_id}")
    print(f"  {entry.from_state.value} → {entry.to_state.value}")
    if entry.changes:
        print(f"  Changes: {entry.changes}")
```

---

### get_trade_at_version

```python
def get_trade_at_version(trade_id: str, version: int) -> Trade
```

Retrieves trade data as it existed at a specific version.

**Parameters:**
- `trade_id` (str): The trade identifier
- `version` (int): Version number (0-indexed)

**Returns:**
- `Trade`: Trade data at specified version

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `InvalidVersionError`: If version number is invalid

**Example:**

```python
# Get original version
original = manager.get_trade_at_version(trade_id, 0)
print(f"Original amount: {original.notional_amount}")

# Get current version
current = manager.get_trade_at_version(trade_id, 1)
print(f"Current amount: {current.notional_amount}")
```

---

### compare_versions

```python
def compare_versions(trade_id: str, version1: int, version2: int) -> dict[str, tuple]
```

Compares two versions and returns differences.

**Parameters:**
- `trade_id` (str): The trade identifier
- `version1` (int): First version (typically older)
- `version2` (int): Second version (typically newer)

**Returns:**
- `dict[str, tuple]`: Dictionary mapping field names to (old_value, new_value) tuples

**Raises:**
- `TradeNotFoundError`: If trade does not exist
- `InvalidVersionError`: If either version is invalid

**Example:**

```python
changes = manager.compare_versions(trade_id, 0, 1)

print("Changes between versions:")
for field, (old, new) in changes.items():
    print(f"  {field}: {old} → {new}")

# Output:
# Changes between versions:
#   notional_amount: 1000000 → 1200000
```

---

### get_current_trade

```python
def get_current_trade(trade_id: str) -> Trade
```

Returns the current version of a trade.

**Parameters:**
- `trade_id` (str): The trade identifier

**Returns:**
- `Trade`: Current trade data

**Raises:**
- `TradeNotFoundError`: If trade does not exist

---

### get_trade_state

```python
def get_trade_state(trade_id: str) -> TradeState
```

Returns the current state of a trade.

**Parameters:**
- `trade_id` (str): The trade identifier

**Returns:**
- `TradeState`: Current state

**Raises:**
- `TradeNotFoundError`: If trade does not exist

---

## Data Models

### Trade

Immutable trade data model (Pydantic BaseModel).

**Fields:**

| Field              | Type            | Description                           |
|--------------------|-----------------|---------------------------------------|
| trading_entity     | str             | Legal entity conducting trade         |
| counterparty       | str             | Entity on other side                  |
| direction          | Direction       | Buy or Sell                           |
| style              | Style           | Forward                               |
| notional_currency  | str             | ISO 4217 currency code (3 letters)    |
| notional_amount    | Decimal         | Trade size (must be > 0)              |
| underlying         | list[str]       | List of currency codes                |
| trade_date         | date            | When trade initiated                  |
| value_date         | date            | When value realized                   |
| delivery_date      | date            | When assets delivered                 |
| strike             | Decimal | None  | Strike price (set during booking)     |

**Validation Rules:**
- Dates must be ordered: `trade_date ≤ value_date ≤ delivery_date`
- Currency codes must be uppercase, 3 letters, valid ISO 4217
- Notional currency must be in underlying list
- Trade objects are immutable (frozen)

---

### HistoryEntry

Immutable audit log entry.

**Fields:**
- `timestamp`: datetime (UTC)
- `user_id`: str
- `action`: ActionType
- `from_state`: TradeState
- `to_state`: TradeState
- `version`: int
- `changes`: dict[str, tuple] | None

---

### ExecutionConfirmation

Execution details for booking.

**Fields:**
- `execution_time`: datetime
- `strike`: Decimal
- `confirmation_id`: str

---

## Exceptions

### Exception Hierarchy

```
TradeWorkflowException (base)
├── ValidationError
│   ├── InvalidTradeDataError
│   ├── InvalidDateOrderError
│   ├── InvalidCurrencyError
│   └── InvalidUnderlyingError
├── StateTransitionError
│   ├── InvalidStateTransitionError
│   └── TerminalStateError
├── AuthorizationError
│   ├── UnauthorizedActionError
│   └── RequesterCannotApproveError
├── TradeNotFoundError
└── InvalidVersionError
```

### Common Exceptions

#### TradeNotFoundError
Raised when accessing a non-existent trade.

```python
try:
    manager.get_trade_state("INVALID-ID")
except TradeNotFoundError as e:
    print(f"Trade not found: {e}")
```

#### RequesterCannotApproveError
Raised when requester tries to accept their own trade.

```python
try:
    manager.accept("trader1", trade_id)  # trader1 is requester
except RequesterCannotApproveError:
    print("Requester cannot accept their own trade")
```

#### InvalidStateTransitionError
Raised when action not allowed from current state.

```python
try:
    manager.send_to_execute("approver1", trade_id)  # Still in PendingApproval
except InvalidStateTransitionError as e:
    print(f"Invalid transition: {e}")
```

#### ValidationError
Raised when trade data fails validation.

```python
try:
    manager.submit("trader1", {"notional_currency": "XXX"})
except InvalidCurrencyError as e:
    print(f"Invalid currency: {e}")
```

---

## Enums

### TradeState

```python
from src.enums import TradeState

TradeState.DRAFT
TradeState.PENDING_APPROVAL
TradeState.NEEDS_REAPPROVAL
TradeState.APPROVED
TradeState.SENT_TO_COUNTERPARTY
TradeState.EXECUTED
TradeState.CANCELLED
```

### ActionType

```python
from src.enums import ActionType

ActionType.SUBMIT
ActionType.ACCEPT
ActionType.APPROVE
ActionType.CANCEL
ActionType.UPDATE
ActionType.SEND_TO_EXECUTE
ActionType.BOOK
```

### Direction

```python
from src.enums import Direction

Direction.BUY
Direction.SELL
```

### Style

```python
from src.enums import Style

Style.FORWARD
```

---

## Best Practices

### 1. Always Use Decimal for Money

```python
from decimal import Decimal

# ✅ Correct
notional_amount = Decimal("1000000")

# ❌ Avoid floats
notional_amount = 1000000.0
```

### 2. Handle Exceptions Appropriately

```python
from src.exceptions import (
    ValidationError,
    StateTransitionError,
    AuthorizationError
)

try:
    manager.accept("user1", trade_id)
except AuthorizationError as e:
    # Handle authorization failure
    log.warning(f"Authorization failed: {e}")
except StateTransitionError as e:
    # Handle invalid state
    log.error(f"Invalid state transition: {e}")
except ValidationError as e:
    # Handle validation error
    log.error(f"Validation failed: {e}")
```

### 3. Check Trade State Before Actions

```python
state = manager.get_trade_state(trade_id)

if state == TradeState.PENDING_APPROVAL:
    # Can accept or update
    pass
elif state == TradeState.APPROVED:
    # Can send to execute
    pass
```

### 4. Use History for Auditing

```python
history = manager.get_trade_history(trade_id)

# Find who performed an action
for entry in history:
    if entry.action == ActionType.ACCEPT:
        print(f"Approved by: {entry.user_id}")
        
# Check if trade was ever updated
has_updates = any(entry.action == ActionType.UPDATE for entry in history)
```

---

## Complete Example

```python
from src.trade_manager import TradeManager
from datetime import date, datetime, timezone
from decimal import Decimal

# Initialize
manager = TradeManager()

# Scenario: Simple approval flow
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

# Submit
trade_id = manager.submit("trader1", trade_details)
print(f"Submitted: {trade_id}")

# Accept
manager.accept("approver1", trade_id)
print(f"State: {manager.get_trade_state(trade_id).value}")

# Send to execute
manager.send_to_execute("approver1", trade_id)
print(f"State: {manager.get_trade_state(trade_id).value}")

# Book
manager.book("trader1", trade_id, {
    "execution_time": datetime.now(timezone.utc),
    "strike": Decimal("1.0850"),
    "confirmation_id": "EXEC-12345"
})
print(f"State: {manager.get_trade_state(trade_id).value}")

# Review history
history = manager.get_trade_history(trade_id)
print(f"\nTotal actions: {len(history)}")
for entry in history:
    print(f"  {entry.action.value} by {entry.user_id}")
```
