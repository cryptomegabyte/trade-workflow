# Quick Start Guide

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Install development dependencies (for testing)
pip install -r requirements-dev.txt
```

## Running the Demo

```bash
# Run the demonstration script showing all three scenarios
PYTHONPATH=. python examples/demo.py
```

## Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage report
pytest --cov=src --cov-report=term --cov-report=html

# Run specific test file
pytest tests/test_trade_manager.py

# Run specific scenario tests
pytest tests/test_scenarios.py -v
```

## Using the Library

```python
from datetime import date
from decimal import Decimal
from src.trade_manager import TradeManager

# Create a trade manager
manager = TradeManager()

# Submit a trade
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

trade_id = manager.submit("user1", trade_details)

# Accept the trade (by a different user)
manager.accept("user2", trade_id)

# Get trade history
history = manager.get_trade_history(trade_id)
for entry in history:
    print(f"{entry.action.value} by {entry.user_id} at {entry.timestamp}")
```

## Code Quality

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

## Project Structure

```
validus_tech_test/
├── src/                    # Source code
│   ├── enums.py           # State and action enumerations
│   ├── models.py          # Data models (Trade, HistoryEntry)
│   ├── validators.py      # Business rule validation
│   ├── state_machine.py   # State transition logic
│   ├── trade_manager.py   # Public API
│   └── exceptions.py      # Custom exceptions
├── tests/                  # Unit tests
│   ├── test_enums.py
│   ├── test_models.py
│   ├── test_validators.py
│   ├── test_state_machine.py
│   ├── test_trade_manager.py
│   └── test_scenarios.py  # Integration tests
├── examples/
│   └── demo.py            # Demonstration script
├── docs/
│   └── ARCHITECTURE.md    # Detailed architecture documentation
├── README.md              # Full documentation
├── requirements.txt       # Production dependencies
├── requirements-dev.txt   # Development dependencies
└── pyproject.toml        # Tool configuration
```

## Key Features

✅ **State Machine**: 7-state workflow with validated transitions  
✅ **Authorization**: Requester vs approver role enforcement  
✅ **Validation**: ISO 4217 currencies, date ordering, business rules  
✅ **Audit Trail**: Complete history with timestamps and user tracking  
✅ **Version Control**: Track and compare trade versions  
✅ **Type Safety**: Full type hints throughout  
✅ **Test Coverage**: 98.83% coverage with 95 tests  

## API Actions

1. **submit** - Create new trade (Draft → PendingApproval)
2. **accept** - Approve trade (PendingApproval → Approved)
3. **approve** - Reapprove after update (NeedsReapproval → Approved)
4. **cancel** - Cancel trade (Any → Cancelled)
5. **update** - Modify trade details (PendingApproval → NeedsReapproval)
6. **send_to_execute** - Send to counterparty (Approved → SentToCounterparty)
7. **book** - Book executed trade (SentToCounterparty → Executed)

## Documentation

- **README.md** - Complete API reference and usage examples
- **docs/ARCHITECTURE.md** - Detailed system architecture and design decisions
- **examples/demo.py** - Working examples of all three scenarios

## Testing Results

```
95 tests passed
98.83% code coverage
All 3 required scenarios implemented and tested
```
