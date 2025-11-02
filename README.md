# Trade Approval Workflow System

A Python library for managing forward contract trade approval workflows with state machine, authorization, validation, and complete audit trail.

[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Code Style](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Type Checked](https://img.shields.io/badge/type%20checked-mypy-blue.svg)](http://mypy-lang.org/)
[![Test Coverage](https://img.shields.io/badge/coverage-98.83%25-brightgreen.svg)](htmlcov/index.html)

## Features

- State Machine with 7 states tracking trade lifecycle
- Role-based authorization (requester vs approver)
- Business rule validation (currencies, dates, amounts)
- Complete audit trail with timestamps
- Version control with comparison tools

## Quick Start

### Installation

```bash
# Clone and setup
git clone <repository-url>
cd validus_tech_test
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Basic Usage

```python
from src.trade_manager import TradeManager
from datetime import date
from decimal import Decimal

manager = TradeManager()

# Submit trade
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

# Approve and execute
manager.accept("approver1", trade_id)
manager.send_to_execute("approver1", trade_id)

# Book execution
from datetime import datetime, timezone
manager.book("trader1", trade_id, {
    "execution_time": datetime.now(timezone.utc),
    "strike": Decimal("1.0850"),
    "confirmation_id": "EXEC-12345"
})
```

## Documentation

- [Quick Start Guide](QUICKSTART.md) - Get running in 5 minutes
- [User Guide](docs/USER_GUIDE.md) - Complete workflows and best practices
- [API Reference](docs/API.md) - Detailed method documentation
- [Architecture](docs/ARCHITECTURE.md) - Design decisions and patterns

## Trade Lifecycle

```text
Draft → PendingApproval → Approved → SentToCounterparty → Executed
                ↓             ↓
        NeedsReapproval   Cancelled
```

**Actions**: submit, accept, approve, update, send_to_execute, book, cancel

## Running Tests

```bash
pytest                                    # Run all tests
pytest --cov=src --cov-report=html        # With coverage
python examples/demo.py                   # See demo
```

Coverage: 98.83% (341 statements, 4 missed)

## Requirements

- Python 3.10+
- Pydantic 2.x
- pytest

## Project Structure

```text
src/            # Core library (6 modules)
tests/          # Test suite (95 tests)
examples/       # Usage examples
docs/           # Documentation
```

## License

See LICENSE file.

---

Built with Python 3.10+ | Pydantic | pytest
