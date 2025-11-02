# Trade Approval Workflow System

A Python library for managing financial forward contract lifecycles through a state-based approval workflow with complete audit history.

[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Code Style](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Type Checked](https://img.shields.io/badge/type%20checked-mypy-blue.svg)](http://mypy-lang.org/)

## 📋 Overview

This library provides an in-memory workflow system for managing trade approvals with:
- ✅ **State Machine**: 7-state workflow with validated transitions
- ✅ **Complete Audit Trail**: Track every action with timestamps and user IDs
- ✅ **Version Control**: View and compare trade details at any point in history
- ✅ **Authorization**: Requester/approver roles with permission enforcement
- ✅ **Validation**: ISO 4217 currency codes, date ordering, business rules

## 🏗️ Architecture

For detailed architecture documentation, see [ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Quick Overview**:
```
TradeManager (Public API)
    ├── StateMachine (Transition Logic)
    ├── Validators (Business Rules)
    └── Models (Data Structures)
```

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd validus_tech_test

# Install dependencies
pip install -r requirements.txt

# Install development dependencies (optional)
pip install -r requirements-dev.txt
```

### Basic Usage

```python
from src.trade_manager import TradeManager
from datetime import date

# Initialize the manager
manager = TradeManager()

# Submit a trade
trade_id = manager.submit(
    user_id="trader1",
    trade_details={
        "trading_entity": "Goldman Sachs",
        "counterparty": "JP Morgan",
        "direction": "Buy",
        "style": "Forward",
        "notional_currency": "USD",
        "notional_amount": 1000000,
        "underlying": ["USD", "EUR"],
        "trade_date": date(2025, 11, 2),
        "value_date": date(2025, 11, 15),
        "delivery_date": date(2025, 12, 1)
    }
)

# Approve the trade
manager.accept(user_id="approver1", trade_id=trade_id)

# Send to execution
manager.send_to_execute(user_id="approver1", trade_id=trade_id)

# Book the trade
manager.book(
    user_id="trader1",
    trade_id=trade_id,
    confirmation={
        "execution_time": "2025-11-02T10:30:00Z",
        "strike": 1.0850,
        "confirmation_id": "EXEC-12345"
    }
)

# View complete history
history = manager.get_trade_history(trade_id)
for entry in history:
    print(f"{entry.timestamp}: {entry.action} by {entry.user_id}")
```

## 📖 API Reference

### Public Methods

#### Trade Lifecycle Actions

##### `submit(user_id: str, trade_details: dict) -> str`
Creates a new trade and transitions from Draft → PendingApproval.

**Parameters**:
- `user_id`: User submitting the trade (becomes requester)
- `trade_details`: Dictionary with all required trade fields

**Returns**: Trade ID

**Raises**: `ValidationError` if trade details are invalid

---

##### `accept(user_id: str, trade_id: str) -> None`
Approves a trade: PendingApproval → Approved.

**Authorization**: Only approvers (not the requester) can accept.

---

##### `approve(user_id: str, trade_id: str) -> None`
Reapproves an updated trade: NeedsReapproval → Approved.

**Authorization**: Only the original requester can reapprove.

---

##### `cancel(user_id: str, trade_id: str) -> None`
Cancels a trade: Any non-terminal state → Cancelled.

**Authorization**: Any user (requester or approver).

---

##### `update(user_id: str, trade_id: str, updated_details: dict) -> None`
Updates trade details: PendingApproval → NeedsReapproval.

**Authorization**: Only approvers (not the requester) can update.

---

##### `send_to_execute(user_id: str, trade_id: str) -> None`
Sends trade to counterparty: Approved → SentToCounterparty.

**Authorization**: Approvers only.

---

##### `book(user_id: str, trade_id: str, confirmation: dict) -> None`
Books executed trade: SentToCounterparty → Executed.

**Confirmation fields**:
- `execution_time`: ISO 8601 timestamp
- `strike`: Strike price (Decimal)
- `confirmation_id`: Execution confirmation ID

**Authorization**: Any user (requester or approver).

---

#### History & Auditing Methods

##### `get_trade_history(trade_id: str) -> List[HistoryEntry]`
Returns complete audit trail for a trade.

**Returns**: List of history entries with:
- `timestamp`: When the action occurred
- `user_id`: Who performed the action
- `action`: What action was performed
- `from_state` / `to_state`: State transition
- `version`: Trade version after action
- `changes`: Dictionary of field changes (for updates)

---

##### `get_trade_at_version(trade_id: str, version: int) -> Trade`
Retrieves trade details as they existed at a specific version.

**Use case**: See what the trade looked like before updates.

---

##### `compare_versions(trade_id: str, v1: int, v2: int) -> Dict[str, Tuple]`
Shows differences between two versions.

**Returns**: Dictionary with format `{field_name: (old_value, new_value)}`

**Example**:
```python
changes = manager.compare_versions("TRD-001", 0, 1)
# {"notional_amount": (1000000, 1200000)}
```

---

## 🔄 State Machine

```
Draft → PendingApproval → NeedsReapproval → Approved → SentToCounterparty → Executed
                 ↓             ↓              ↓              ↓
              Cancelled    Cancelled      Cancelled      Cancelled
```

### Valid Transitions

| From State           | Action          | To State             |
|----------------------|-----------------|----------------------|
| Draft                | Submit          | PendingApproval      |
| PendingApproval      | Accept          | Approved             |
| PendingApproval      | Update          | NeedsReapproval      |
| PendingApproval      | Cancel          | Cancelled            |
| NeedsReapproval      | Approve         | Approved             |
| NeedsReapproval      | Cancel          | Cancelled            |
| Approved             | SendToExecute   | SentToCounterparty   |
| Approved             | Cancel          | Cancelled            |
| SentToCounterparty   | Book            | Executed             |
| SentToCounterparty   | Cancel          | Cancelled            |

## 📝 Example Scenarios

### Scenario 1: Simple Approval Flow

```python
manager = TradeManager()

# User1 submits trade
trade_id = manager.submit("user1", trade_details)
# State: Draft → PendingApproval

# User2 accepts trade
manager.accept("user2", trade_id)
# State: PendingApproval → Approved

# User2 sends to execute
manager.send_to_execute("user2", trade_id)
# State: Approved → SentToCounterparty

# User1 books trade
manager.book("user1", trade_id, confirmation)
# State: SentToCounterparty → Executed
```

### Scenario 2: Update Requiring Reapproval

```python
# User1 submits trade
trade_id = manager.submit("user1", trade_details)

# User2 updates notional amount
manager.update("user2", trade_id, {"notional_amount": 1200000})
# State: PendingApproval → NeedsReapproval

# User1 reapproves
manager.approve("user1", trade_id)
# State: NeedsReapproval → Approved
```

### Scenario 3: Cancellation

```python
# User1 submits trade
trade_id = manager.submit("user1", trade_details)

# User2 cancels
manager.cancel("user2", trade_id)
# State: PendingApproval → Cancelled
```

## 🧪 Testing

### Run All Tests

```bash
# Run test suite
pytest

# With coverage report
pytest --cov=src --cov-report=html --cov-report=term

# Run specific test file
pytest tests/test_trade_manager.py

# Run with verbose output
pytest -v
```

### Test Coverage

Target: **>95% coverage** across all modules

```bash
# Generate coverage report
pytest --cov=src --cov-report=html

# View in browser
open htmlcov/index.html
```

## 🛠️ Development

### Project Structure

```
validus_tech_test/
├── src/
│   ├── __init__.py
│   ├── models.py              # Data models (Trade, HistoryEntry)
│   ├── enums.py               # TradeState, ActionType enums
│   ├── validators.py          # Business rule validation
│   ├── state_machine.py       # State transition logic
│   ├── trade_manager.py       # Public API
│   └── exceptions.py          # Custom exceptions
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_validators.py
│   ├── test_state_machine.py
│   ├── test_trade_manager.py
│   └── test_scenarios.py      # Integration tests
├── examples/
│   └── demo.py                # Demonstration script
├── docs/
│   └── ARCHITECTURE.md        # Detailed architecture
├── requirements.txt           # Production dependencies
├── requirements-dev.txt       # Development dependencies
├── pyproject.toml            # Tool configuration
├── .gitignore
└── README.md
```

### Code Quality Tools

```bash
# Format code
black src/ tests/

# Type checking
mypy src/

# Linting
ruff check src/ tests/

# Run all quality checks
black src/ tests/ && mypy src/ && ruff check src/ tests/ && pytest
```

## 📚 Trade Data Model

### Required Fields

```python
{
    "trading_entity": str,           # Legal entity conducting trade
    "counterparty": str,              # Entity on other side
    "direction": "Buy" | "Sell",     # Trade direction
    "style": "Forward",               # Contract style
    "notional_currency": str,         # ISO 4217 code (e.g., "USD")
    "notional_amount": Decimal,       # Trade size
    "underlying": List[str],          # List of currencies
    "trade_date": date,               # When trade initiated
    "value_date": date,               # When value realized
    "delivery_date": date,            # When assets delivered
    "strike": Optional[Decimal]       # Set during booking
}
```

### Validation Rules

1. **Date Ordering**: `trade_date ≤ value_date ≤ delivery_date`
2. **Currency Code**: Must be valid ISO 4217 (EUR, GBP, USD, etc.)
3. **Underlying**: Must include notional currency
4. **Strike**: Only available after execution (booking)

## 🔒 Authorization Rules

| Action          | Who Can Execute                     |
|-----------------|-------------------------------------|
| Submit          | Anyone (becomes requester)          |
| Accept          | Approvers (not requester)           |
| Update          | Approvers (not requester)           |
| Approve         | Original requester only             |
| SendToExecute   | Approvers                           |
| Book            | Anyone (requester or approver)      |
| Cancel          | Anyone (requester or approver)      |

## ⚠️ Error Handling

The system raises specific exceptions for different error conditions:

```python
from src.exceptions import (
    ValidationError,
    StateTransitionError,
    AuthorizationError
)

try:
    manager.accept("user1", trade_id)
except AuthorizationError as e:
    print(f"Authorization failed: {e}")
except StateTransitionError as e:
    print(f"Invalid state transition: {e}")
except ValidationError as e:
    print(f"Validation failed: {e}")
```

## 🎯 Design Principles

1. **Immutability**: History is append-only, never modified
2. **Type Safety**: Full type hints throughout codebase
3. **Validation**: Fail fast with clear error messages
4. **Separation of Concerns**: Clear component boundaries
5. **Testability**: Pure functions and dependency injection

## 📦 Dependencies

### Production

- **pydantic** (v2.x): Data validation and settings management
- **python-dateutil**: Date parsing and manipulation

### Development

- **pytest**: Testing framework
- **pytest-cov**: Coverage reporting
- **black**: Code formatting
- **mypy**: Static type checking
- **ruff**: Fast Python linter

## 📄 License

This project is created as a technical assessment.

## 🤝 Contributing

This is a technical test project. For questions or clarifications, please contact the author.

---

**Author**: silvercoder007  
**Date**: November 2, 2025  
**Purpose**: Technical Assessment - Trade Approval Workflow System
