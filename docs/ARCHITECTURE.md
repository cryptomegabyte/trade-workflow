# Trade Approval System - Architecture Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture Principles](#architecture-principles)
3. [Component Design](#component-design)
4. [Class Diagram](#class-diagram)
5. [State Machine Design](#state-machine-design)
6. [Data Flow](#data-flow)
7. [Design Patterns](#design-patterns)
8. [Security & Authorization](#security--authorization)

---

## System Overview

The Trade Approval System is an **in-memory library** that manages the lifecycle of financial forward contracts through a state-based workflow. It provides a public API for creating, approving, updating, and executing trades while maintaining complete audit history.

### Key Characteristics
- **Type**: Python library (not a web service)
- **Storage**: In-memory (no database)
- **Paradigm**: Object-oriented with functional validation
- **State Management**: Explicit state machine with guarded transitions
- **History**: Immutable audit trail with version tracking

---

## Architecture Principles

### 1. **Separation of Concerns**
Each component has a single, well-defined responsibility:
- **Models**: Data structures only (no business logic)
- **Validators**: Business rule enforcement (pure functions)
- **State Machine**: State transition logic and authorization
- **Trade Manager**: Public API orchestration

### 2. **Immutability**
- Trade history is append-only (no modifications)
- Each update creates a new version
- Historical data remains unchanged for audit compliance

### 3. **Type Safety**
- Full type hints throughout codebase
- Runtime validation with Pydantic
- Static type checking with mypy compatibility

### 4. **Fail Fast**
- Validate inputs before state changes
- Explicit exceptions with clear error messages
- No partial state updates (atomic operations)

### 5. **Testability**
- Pure functions where possible (validators)
- Dependency injection ready
- Clear interfaces for mocking

---

## Component Design

### High-Level Architecture

```
┌─────────────────────────────────────────────────┐
│            TradeManager (Public API)            │
│  - submit()      - accept()      - approve()    │
│  - cancel()      - update()      - send_to_execute()
│  - book()        - get_history() - get_version()│
└─────────────────┬───────────────────────────────┘
                  │
        ┌─────────┴─────────┐
        │                   │
┌───────▼────────┐  ┌──────▼───────────┐
│  StateMachine  │  │   Validators     │
│  - validate    │  │  - trade_data    │
│    transition  │  │  - dates         │
│  - check auth  │  │  - currencies    │
└───────┬────────┘  │  - authorization │
        │           └──────────────────┘
        │
┌───────▼────────────────────────────┐
│         Data Models               │
│  - Trade (immutable)              │
│  - TradeState (enum)              │
│  - ActionType (enum)              │
│  - HistoryEntry (immutable)       │
└───────────────────────────────────┘
```

### Component Descriptions

#### **1. Data Models** (`models.py`)

**Purpose**: Define data structures with validation

**Classes**:
- `Trade`: Core trade data (frozen dataclass)
- `TradeVersion`: Versioned trade with metadata
- `HistoryEntry`: Audit log entry (frozen)
- `ExecutionConfirmation`: Booking details with strike price

**Design Decisions**:
- Use Pydantic for automatic validation
- Frozen/immutable to prevent accidental modifications
- Rich type annotations for IDE support

#### **2. Enums** (`enums.py`)

**Purpose**: Define allowed states and actions

**Enums**:
- `TradeState`: 7 states (Draft → ... → Executed/Cancelled)
- `ActionType`: 7 actions (Submit, Accept, Approve, etc.)
- `Direction`: Buy/Sell
- `Style`: Forward

**Design Decisions**:
- Use string enums for JSON serialization
- Explicit over implicit
- Type-safe state references

#### **3. Validators** (`validators.py`)

**Purpose**: Enforce business rules

**Functions**:
- `validate_trade_data()`: Complete trade validation
- `validate_dates()`: Date ordering rules
- `validate_currency()`: ISO 4217 compliance
- `validate_underlying()`: Notional currency in underlying
- `validate_authorization()`: Permission checks

**Design Decisions**:
- Pure functions (no side effects)
- Single responsibility per validator
- Return clear error messages
- Composable validation logic

#### **4. State Machine** (`state_machine.py`)

**Purpose**: Manage state transitions and authorization

**Class**: `TradeStateMachine`

**Methods**:
- `can_transition()`: Check if transition is allowed
- `validate_transition()`: Raises exception if invalid
- `get_allowed_actions()`: Return valid actions for current state
- `is_authorized()`: Check user permissions for action

**State Transition Table**:
```python
TRANSITIONS = {
    TradeState.DRAFT: [ActionType.SUBMIT],
    TradeState.PENDING_APPROVAL: [ActionType.ACCEPT, ActionType.UPDATE, ActionType.CANCEL],
    TradeState.NEEDS_REAPPROVAL: [ActionType.APPROVE, ActionType.CANCEL],
    TradeState.APPROVED: [ActionType.SEND_TO_EXECUTE, ActionType.CANCEL],
    TradeState.SENT_TO_COUNTERPARTY: [ActionType.BOOK, ActionType.CANCEL],
    TradeState.EXECUTED: [],  # Terminal
    TradeState.CANCELLED: []   # Terminal
}
```

**Design Decisions**:
- Declarative transition rules
- Authorization integrated with state logic
- Clear separation: state rules vs business rules

#### **5. Trade Manager** (`trade_manager.py`)

**Purpose**: Public API and orchestration

**Class**: `TradeManager`

**Core Methods** (Public API):
```python
def submit(user_id: str, trade_details: dict) -> str
def accept(user_id: str, trade_id: str) -> None
def approve(user_id: str, trade_id: str) -> None
def cancel(user_id: str, trade_id: str) -> None
def update(user_id: str, trade_id: str, updated_details: dict) -> None
def send_to_execute(user_id: str, trade_id: str) -> None
def book(user_id: str, trade_id: str, confirmation: dict) -> None
```

**History Methods**:
```python
def get_trade_history(trade_id: str) -> List[HistoryEntry]
def get_trade_at_version(trade_id: str, version: int) -> Trade
def compare_versions(trade_id: str, v1: int, v2: int) -> dict
```

**Internal Storage**:
```python
{
    "trades": {
        "trade_id": {
            "current_state": TradeState.APPROVED,
            "current_version": 2,
            "requester_id": "user1",
            "versions": [
                TradeVersion(...),  # v0
                TradeVersion(...),  # v1
            ]
        }
    },
    "history": {
        "trade_id": [
            HistoryEntry(...),
            HistoryEntry(...),
        ]
    }
}
```

**Design Decisions**:
- Single source of truth for all trades
- Version history maintained separately from state
- All mutations go through action methods
- Consistent error handling

#### **6. Exceptions** (`exceptions.py`)

**Purpose**: Clear error communication

**Exception Hierarchy**:
```
TradeWorkflowException (base)
├── ValidationError
│   ├── InvalidTradeDataError
│   ├── InvalidDateOrderError
│   └── InvalidCurrencyError
├── StateTransitionError
│   ├── InvalidStateTransitionError
│   └── TerminalStateError
└── AuthorizationError
    ├── UnauthorizedActionError
    └── RequesterCannotApproveError
```

---

## Class Diagram

```
┌─────────────────────────────────────────────────────────┐
│                     TradeManager                         │
├─────────────────────────────────────────────────────────┤
│ - _trades: Dict[str, TradeRecord]                       │
│ - _history: Dict[str, List[HistoryEntry]]               │
├─────────────────────────────────────────────────────────┤
│ + submit(user_id, trade_details) → str                  │
│ + accept(user_id, trade_id)                             │
│ + approve(user_id, trade_id)                            │
│ + cancel(user_id, trade_id)                             │
│ + update(user_id, trade_id, details)                    │
│ + send_to_execute(user_id, trade_id)                    │
│ + book(user_id, trade_id, confirmation)                 │
│ + get_trade_history(trade_id) → List[HistoryEntry]      │
│ + get_trade_at_version(trade_id, version) → Trade       │
│ + compare_versions(trade_id, v1, v2) → Dict             │
└────────────────┬────────────────────────────────────────┘
                 │ uses
                 │
    ┌────────────┴──────────────┐
    │                           │
┌───▼──────────────────┐  ┌────▼─────────────────┐
│  TradeStateMachine   │  │    Validators        │
├──────────────────────┤  ├──────────────────────┤
│ - TRANSITIONS: Dict  │  │ (pure functions)     │
├──────────────────────┤  ├──────────────────────┤
│ + can_transition()   │  │ validate_trade_data()│
│ + validate_trans()   │  │ validate_dates()     │
│ + is_authorized()    │  │ validate_currency()  │
│ + get_allowed_acts() │  │ validate_underlying()│
└──────────────────────┘  │ validate_auth()      │
                          └──────────────────────┘

┌────────────────────────────────────────────────┐
│              Data Models                       │
├────────────────────────────────────────────────┤
│ Trade (BaseModel)                              │
│  - trading_entity: str                         │
│  - counterparty: str                           │
│  - direction: Direction                        │
│  - style: Style                                │
│  - notional_currency: str                      │
│  - notional_amount: Decimal                    │
│  - underlying: List[str]                       │
│  - trade_date: date                            │
│  - value_date: date                            │
│  - delivery_date: date                         │
│  - strike: Optional[Decimal]                   │
├────────────────────────────────────────────────┤
│ HistoryEntry (BaseModel)                       │
│  - timestamp: datetime                         │
│  - user_id: str                                │
│  - action: ActionType                          │
│  - from_state: TradeState                      │
│  - to_state: TradeState                        │
│  - version: int                                │
│  - changes: Optional[Dict]                     │
└────────────────────────────────────────────────┘
```

---

## State Machine Design

### State Transition Diagram

```
                    ┌──────────────┐
                    │    DRAFT     │
                    └──────┬───────┘
                           │ Submit
                           │
                    ┌──────▼──────────────┐
              ┌─────┤ PENDING_APPROVAL    ├─────┐
              │     └──────┬──────────────┘     │
              │ Update     │ Accept             │ Cancel
              │            │                    │
        ┌─────▼────────┐   │              ┌─────▼─────┐
        │ NEEDS_       │   │              │ CANCELLED │
        │ REAPPROVAL   │   │              │ (terminal)│
        └─────┬────────┘   │              └───────────┘
              │ Approve    │
              │            │
              │     ┌──────▼───────┐
              └─────►   APPROVED   ├─────┐
                    └──────┬───────┘     │
                           │ SendToExecute│ Cancel
                           │             │
                    ┌──────▼─────────────┴──┐
                    │ SENT_TO_COUNTERPARTY  ├─────┐
                    └──────┬────────────────┘     │
                           │ Book                 │ Cancel
                           │                      │
                    ┌──────▼────────┐      ┌──────▼─────┐
                    │   EXECUTED    │      │ CANCELLED  │
                    │  (terminal)   │      │ (terminal) │
                    └───────────────┘      └────────────┘
```

### Authorization Matrix

| Action          | State               | Who Can Execute                          |
|-----------------|---------------------|------------------------------------------|
| Submit          | Draft               | Anyone (becomes requester)               |
| Accept          | PendingApproval     | Approvers (not requester)                |
| Update          | PendingApproval     | Approvers (not requester)                |
| Approve         | NeedsReapproval     | Original requester only                  |
| SendToExecute   | Approved            | Approvers                                |
| Book            | SentToCounterparty  | Anyone (requester or approver)           |
| Cancel          | Any non-terminal    | Anyone (requester or approver)           |

---

## Data Flow

### Example: Submit → Accept → SendToExecute → Book

```
1. Submit Trade
   ┌─────────────────────────────────────────────────────┐
   │ User1 calls: manager.submit("user1", trade_details) │
   └───────────────────┬─────────────────────────────────┘
                       │
   ┌───────────────────▼──────────────────────────────┐
   │ Validate trade_details (dates, currency, etc.)   │
   └───────────────────┬──────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────────┐
   │ Create Trade object (version 0)                    │
   │ State: DRAFT → PENDING_APPROVAL                    │
   │ Store: requester_id = "user1"                      │
   └───────────────────┬────────────────────────────────┘
                       │
   ┌───────────────────▼──────────────────────────────┐
   │ Create HistoryEntry:                             │
   │   action=SUBMIT, from=DRAFT, to=PENDING_APPROVAL │
   └───────────────────┬──────────────────────────────┘
                       │
   ┌───────────────────▼──────────────────────────────┐
   │ Return: trade_id = "TRD-001"                     │
   └──────────────────────────────────────────────────┘


2. Accept Trade
   ┌─────────────────────────────────────────────┐
   │ User2 calls: manager.accept("user2", "TRD-001") │
   └───────────────────┬─────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Check authorization: user2 ≠ user1 (requester) │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Check state: PENDING_APPROVAL allows ACCEPT     │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Transition: PENDING_APPROVAL → APPROVED        │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Record HistoryEntry: action=ACCEPT              │
   └────────────────────────────────────────────────┘


3. Send to Execute
   ┌──────────────────────────────────────────────────────┐
   │ User2 calls: manager.send_to_execute("user2", "TRD-001") │
   └───────────────────┬──────────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Check: APPROVED allows SEND_TO_EXECUTE         │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Transition: APPROVED → SENT_TO_COUNTERPARTY    │
   └────────────────────────────────────────────────┘


4. Book Trade
   ┌─────────────────────────────────────────────────────┐
   │ User1 calls: manager.book("user1", "TRD-001", {...}) │
   └───────────────────┬─────────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Create new Trade version with strike price     │
   │ Version: 0 → 1                                 │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Transition: SENT_TO_COUNTERPARTY → EXECUTED    │
   └───────────────────┬────────────────────────────┘
                       │
   ┌───────────────────▼────────────────────────────┐
   │ Record HistoryEntry with version change        │
   └────────────────────────────────────────────────┘
```

---

## Design Patterns

### 1. **State Pattern**
- Encapsulates state-specific behavior
- State transitions are explicit and validated
- Prevents invalid state changes

### 2. **Repository Pattern**
- `TradeManager` acts as in-memory repository
- Abstracts storage mechanism
- Could be replaced with database later

### 3. **Command Pattern**
- Each action (Submit, Accept, etc.) is a command
- History stores executed commands
- Enables audit trail and potential undo

### 4. **Factory Pattern**
- Trade and HistoryEntry creation through validated constructors
- Pydantic acts as factory with validation

### 5. **Strategy Pattern**
- Different validation strategies for different rules
- Composable validators
- Easy to add new validation rules

---

## Security & Authorization

### Authorization Model

**Two Roles**:
1. **Requester**: User who submitted the trade
2. **Approver**: Any user who is not the requester

**Rules Enforced**:
```python
# Requester cannot approve their own trades
if action == ActionType.ACCEPT and user_id == requester_id:
    raise UnauthorizedActionError("Requester cannot accept their own trade")

# Only requester can reapprove after update
if action == ActionType.APPROVE and user_id != requester_id:
    raise UnauthorizedActionError("Only original requester can reapprove")

# Both can cancel and book
if action in [ActionType.CANCEL, ActionType.BOOK]:
    return True  # Any authenticated user
```

### Audit Trail

Every action creates an immutable `HistoryEntry`:
```python
HistoryEntry(
    timestamp=datetime.now(UTC),
    user_id="user2",
    action=ActionType.ACCEPT,
    from_state=TradeState.PENDING_APPROVAL,
    to_state=TradeState.APPROVED,
    version=0,
    changes=None  # or dict of field changes
)
```

**Guarantees**:
- ✅ Complete audit trail
- ✅ Non-repudiation (user IDs recorded)
- ✅ Tamper-proof (immutable records)
- ✅ Time-ordered (timestamps)
- ✅ Version tracking (can reconstruct any point in time)

---

## Technology Stack Summary

| Component         | Technology      | Rationale                                    |
|-------------------|-----------------|----------------------------------------------|
| Language          | Python 3.10+    | Modern features, type hints, pattern matching|
| Data Validation   | Pydantic v2     | Industry standard, excellent validation      |
| Testing           | pytest          | Better fixtures, parametrize, clear output   |
| Type Checking     | mypy (optional) | Static analysis for type safety              |
| Code Formatting   | black           | Consistent style, zero configuration         |
| Linting           | ruff            | Fast, comprehensive Python linter            |
| Currency Validation| ISO 4217 list  | Built-in validation, no external dependency  |

---

## Quality Metrics

**Target Metrics**:
- ✅ Test Coverage: > 95%
- ✅ Type Coverage: 100% (all functions typed)
- ✅ Cyclomatic Complexity: < 10 per function
- ✅ Documentation: All public methods have docstrings
- ✅ Code Style: 100% black compliant

---

## Future Extensibility

The architecture supports future enhancements:

1. **Persistence Layer**
   - Replace in-memory storage with database
   - `TradeManager` interface remains unchanged

2. **REST API**
   - Add FastAPI wrapper around `TradeManager`
   - Existing library becomes business logic layer

3. **Event-Driven Architecture**
   - Emit events on state transitions
   - Enable webhooks/notifications

4. **Advanced Authorization**
   - Add role-based access control (RBAC)
   - Integrate with identity providers

5. **Multi-Currency Support**
   - Extend validation for cross-currency rules
   - Add currency conversion logic

6. **Workflow Customization**
   - Make state machine configurable
   - Support different approval chains

---

## Conclusion

This architecture prioritizes:
- ✅ **Clarity**: Easy to understand and maintain
- ✅ **Correctness**: Validated at every step
- ✅ **Testability**: Pure functions, clear interfaces
- ✅ **Auditability**: Complete history tracking
- ✅ **Extensibility**: Ready for future enhancements

The design follows SOLID principles and industry best practices for financial systems where correctness, auditability, and maintainability are paramount.
