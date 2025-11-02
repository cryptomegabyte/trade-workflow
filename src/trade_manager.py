"""Trade Manager - Public API for trade workflow management."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional

from .enums import ActionType, TradeState
from .exceptions import InvalidVersionError, TradeNotFoundError
from .models import (
    ExecutionConfirmation,
    HistoryEntry,
    Trade,
    TradeRecord,
    TradeVersion,
)
from .state_machine import TradeStateMachine
from .validators import validate_authorization, validate_trade_data


class TradeManager:
    """Main API for managing trade lifecycle and workflow.
    
    This class provides the public interface for:
    - Creating and managing trades
    - Performing workflow actions (submit, accept, approve, etc.)
    - Tracking complete audit history
    - Viewing and comparing trade versions
    
    All trades are stored in-memory with complete version history.
    """

    def __init__(self) -> None:
        """Initialize a new TradeManager with empty storage."""
        self._trades: dict[str, TradeRecord] = {}
        self._history: dict[str, list[HistoryEntry]] = {}

    def _generate_trade_id(self) -> str:
        """Generate a unique trade ID."""
        return f"TRD-{uuid.uuid4().hex[:8].upper()}"

    def _get_trade_record(self, trade_id: str) -> TradeRecord:
        """Get a trade record by ID.
        
        Args:
            trade_id: The trade identifier
            
        Returns:
            The trade record
            
        Raises:
            TradeNotFoundError: If trade does not exist
        """
        if trade_id not in self._trades:
            raise TradeNotFoundError(f"Trade {trade_id} not found")
        return self._trades[trade_id]

    def _add_history_entry(
        self,
        trade_id: str,
        user_id: str,
        action: ActionType,
        from_state: TradeState,
        to_state: TradeState,
        version: int,
        changes: Optional[dict[str, tuple[Any, Any]]] = None,
    ) -> None:
        """Add an entry to the trade history.
        
        Args:
            trade_id: The trade identifier
            user_id: User performing the action
            action: Action being performed
            from_state: State before transition
            to_state: State after transition
            version: Trade version after action
            changes: Optional dictionary of field changes
        """
        entry = HistoryEntry(
            timestamp=datetime.now(timezone.utc),
            user_id=user_id,
            action=action,
            from_state=from_state,
            to_state=to_state,
            version=version,
            changes=changes,
        )

        if trade_id not in self._history:
            self._history[trade_id] = []
        self._history[trade_id].append(entry)

    def _create_new_version(
        self, trade: Trade, user_id: str, current_version: int
    ) -> TradeVersion:
        """Create a new version of a trade.
        
        Args:
            trade: The trade data
            user_id: User creating the version
            current_version: The version number
            
        Returns:
            A new TradeVersion instance
        """
        return TradeVersion(
            version=current_version,
            trade=trade,
            created_at=datetime.now(timezone.utc),
            created_by=user_id,
        )

    def _compare_trades(self, trade1: Trade, trade2: Trade) -> dict[str, tuple[Any, Any]]:
        """Compare two trade versions and return differences.
        
        Args:
            trade1: First trade (older version)
            trade2: Second trade (newer version)
            
        Returns:
            Dictionary of changes: {field_name: (old_value, new_value)}
        """
        changes: dict[str, tuple[Any, Any]] = {}
        
        for field in Trade.model_fields:
            old_value = getattr(trade1, field)
            new_value = getattr(trade2, field)
            
            if old_value != new_value:
                changes[field] = (old_value, new_value)
        
        return changes

    def submit(self, user_id: str, trade_details: dict[str, Any]) -> str:
        """Submit a new trade (Draft → PendingApproval).
        
        Creates a new trade request and transitions it to pending approval state.
        The submitting user becomes the requester for this trade.
        
        Args:
            user_id: User submitting the trade (becomes requester)
            trade_details: Dictionary containing all required trade fields
            
        Returns:
            The generated trade ID
            
        Raises:
            ValidationError: If trade data is invalid
            
        Example:
            >>> manager = TradeManager()
            >>> trade_id = manager.submit("user1", {
            ...     "trading_entity": "Goldman Sachs",
            ...     "counterparty": "JP Morgan",
            ...     "direction": "Buy",
            ...     "style": "Forward",
            ...     "notional_currency": "USD",
            ...     "notional_amount": 1000000,
            ...     "underlying": ["USD", "EUR"],
            ...     "trade_date": date(2025, 11, 2),
            ...     "value_date": date(2025, 11, 15),
            ...     "delivery_date": date(2025, 12, 1)
            ... })
        """
        # Validate trade data
        validate_trade_data(trade_details)
        
        # Create Trade object (Pydantic will validate)
        trade = Trade(**trade_details)
        
        # Generate trade ID
        trade_id = self._generate_trade_id()
        
        # Create initial version
        version = self._create_new_version(trade, user_id, 0)
        
        # Create trade record
        trade_record = TradeRecord(
            trade_id=trade_id,
            current_state=TradeState.PENDING_APPROVAL,  # After submit
            current_version=0,
            requester_id=user_id,
            versions=[version],
            created_at=datetime.now(timezone.utc),
        )
        
        # Store trade
        self._trades[trade_id] = trade_record
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.SUBMIT,
            from_state=TradeState.DRAFT,
            to_state=TradeState.PENDING_APPROVAL,
            version=0,
        )
        
        return trade_id

    def accept(self, user_id: str, trade_id: str) -> None:
        """Accept a trade (PendingApproval → Approved).
        
        Approves a pending trade. Only approvers (not the requester) can accept.
        
        Args:
            user_id: User accepting the trade (must be an approver)
            trade_id: The trade identifier
            
        Raises:
            TradeNotFoundError: If trade does not exist
            AuthorizationError: If user is not authorized (e.g., is the requester)
            StateTransitionError: If trade is not in PendingApproval state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.ACCEPT,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.ACCEPT)
        
        # Update state
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.ACCEPT,
            from_state=from_state,
            to_state=to_state,
            version=trade_record.current_version,
        )

    def approve(self, user_id: str, trade_id: str) -> None:
        """Reapprove a trade after update (NeedsReapproval → Approved).
        
        After an approver updates a trade, the original requester must reapprove it.
        Only the original requester can perform this action.
        
        Args:
            user_id: User reapproving the trade (must be original requester)
            trade_id: The trade identifier
            
        Raises:
            TradeNotFoundError: If trade does not exist
            AuthorizationError: If user is not the original requester
            StateTransitionError: If trade is not in NeedsReapproval state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.APPROVE,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.APPROVE)
        
        # Update state
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.APPROVE,
            from_state=from_state,
            to_state=to_state,
            version=trade_record.current_version,
        )

    def cancel(self, user_id: str, trade_id: str) -> None:
        """Cancel a trade (Any non-terminal state → Cancelled).
        
        Cancels a trade from any non-terminal state. Both requesters and approvers
        can cancel trades.
        
        Args:
            user_id: User cancelling the trade
            trade_id: The trade identifier
            
        Raises:
            TradeNotFoundError: If trade does not exist
            StateTransitionError: If trade is in a terminal state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.CANCEL,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.CANCEL)
        
        # Update state
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.CANCEL,
            from_state=from_state,
            to_state=to_state,
            version=trade_record.current_version,
        )

    def update(self, user_id: str, trade_id: str, updated_details: dict[str, Any]) -> None:
        """Update trade details (PendingApproval → NeedsReapproval).
        
        Updates trade details while in pending approval state. Only approvers
        (not the requester) can update. After update, the original requester
        must reapprove the trade.
        
        Args:
            user_id: User updating the trade (must be an approver)
            trade_id: The trade identifier
            updated_details: Dictionary containing fields to update
            
        Raises:
            TradeNotFoundError: If trade does not exist
            AuthorizationError: If user is the requester
            ValidationError: If updated data is invalid
            StateTransitionError: If trade is not in PendingApproval state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.UPDATE,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.UPDATE)
        
        # Get current trade data
        current_trade = trade_record.get_current_trade()
        current_data = current_trade.model_dump()
        
        # Merge with updates
        updated_data = {**current_data, **updated_details}
        
        # Validate updated data
        validate_trade_data(updated_data)
        
        # Create new Trade object
        updated_trade = Trade(**updated_data)
        
        # Calculate changes
        changes = self._compare_trades(current_trade, updated_trade)
        
        # Create new version
        new_version_number = len(trade_record.versions)
        new_version = self._create_new_version(updated_trade, user_id, new_version_number)
        
        # Update trade record
        trade_record.versions.append(new_version)
        trade_record.current_version = new_version_number
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.UPDATE,
            from_state=from_state,
            to_state=to_state,
            version=new_version_number,
            changes=changes,
        )

    def send_to_execute(self, user_id: str, trade_id: str) -> None:
        """Send trade to counterparty (Approved → SentToCounterparty).
        
        Sends an approved trade to the counterparty for execution.
        Only approvers can perform this action.
        
        Args:
            user_id: User sending to execute (must be an approver)
            trade_id: The trade identifier
            
        Raises:
            TradeNotFoundError: If trade does not exist
            AuthorizationError: If user is the requester
            StateTransitionError: If trade is not in Approved state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.SEND_TO_EXECUTE,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.SEND_TO_EXECUTE)
        
        # Update state
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.SEND_TO_EXECUTE,
            from_state=from_state,
            to_state=to_state,
            version=trade_record.current_version,
        )

    def book(
        self, user_id: str, trade_id: str, confirmation: dict[str, Any]
    ) -> None:
        """Book executed trade (SentToCounterparty → Executed).
        
        Books a trade after execution, adding the strike price. Both requesters
        and approvers can book trades.
        
        Args:
            user_id: User booking the trade
            trade_id: The trade identifier
            confirmation: Execution confirmation with strike price
                         Required fields: execution_time, strike, confirmation_id
            
        Raises:
            TradeNotFoundError: If trade does not exist
            ValidationError: If confirmation data is invalid
            StateTransitionError: If trade is not in SentToCounterparty state
        """
        trade_record = self._get_trade_record(trade_id)
        
        # Validate authorization
        validate_authorization(
            ActionType.BOOK,
            user_id,
            trade_record.requester_id,
            trade_record.current_state,
        )
        
        # Validate and get next state
        from_state = trade_record.current_state
        to_state = TradeStateMachine.validate_transition(from_state, ActionType.BOOK)
        
        # Validate execution confirmation
        exec_conf = ExecutionConfirmation(**confirmation)
        
        # Get current trade and add strike price
        current_trade = trade_record.get_current_trade()
        current_data = current_trade.model_dump()
        current_data["strike"] = exec_conf.strike
        
        # Create new trade with strike
        updated_trade = Trade(**current_data)
        
        # Calculate changes
        changes = self._compare_trades(current_trade, updated_trade)
        
        # Create new version
        new_version_number = len(trade_record.versions)
        new_version = self._create_new_version(updated_trade, user_id, new_version_number)
        
        # Update trade record
        trade_record.versions.append(new_version)
        trade_record.current_version = new_version_number
        trade_record.current_state = to_state
        
        # Add history entry
        self._add_history_entry(
            trade_id=trade_id,
            user_id=user_id,
            action=ActionType.BOOK,
            from_state=from_state,
            to_state=to_state,
            version=new_version_number,
            changes=changes,
        )

    def get_trade_history(self, trade_id: str) -> list[HistoryEntry]:
        """Get complete audit trail for a trade.
        
        Returns all actions performed on the trade in chronological order.
        
        Args:
            trade_id: The trade identifier
            
        Returns:
            List of history entries
            
        Raises:
            TradeNotFoundError: If trade does not exist
        """
        # Verify trade exists
        self._get_trade_record(trade_id)
        
        return self._history.get(trade_id, [])

    def get_trade_at_version(self, trade_id: str, version: int) -> Trade:
        """Get trade data as it existed at a specific version.
        
        Args:
            trade_id: The trade identifier
            version: The version number (0-indexed)
            
        Returns:
            Trade data at the specified version
            
        Raises:
            TradeNotFoundError: If trade does not exist
            InvalidVersionError: If version number is invalid
        """
        trade_record = self._get_trade_record(trade_id)
        
        try:
            return trade_record.get_trade_at_version(version)
        except IndexError:
            raise InvalidVersionError(
                f"Invalid version {version} for trade {trade_id}. "
                f"Valid versions: 0-{trade_record.current_version}"
            )

    def compare_versions(
        self, trade_id: str, version1: int, version2: int
    ) -> dict[str, tuple[Any, Any]]:
        """Compare two versions of a trade and show differences.
        
        Args:
            trade_id: The trade identifier
            version1: First version number (older)
            version2: Second version number (newer)
            
        Returns:
            Dictionary of changes: {field_name: (old_value, new_value)}
            
        Raises:
            TradeNotFoundError: If trade does not exist
            InvalidVersionError: If either version number is invalid
        """
        trade1 = self.get_trade_at_version(trade_id, version1)
        trade2 = self.get_trade_at_version(trade_id, version2)
        
        return self._compare_trades(trade1, trade2)

    def get_current_trade(self, trade_id: str) -> Trade:
        """Get the current version of a trade.
        
        Args:
            trade_id: The trade identifier
            
        Returns:
            Current trade data
            
        Raises:
            TradeNotFoundError: If trade does not exist
        """
        trade_record = self._get_trade_record(trade_id)
        return trade_record.get_current_trade()

    def get_trade_state(self, trade_id: str) -> TradeState:
        """Get the current state of a trade.
        
        Args:
            trade_id: The trade identifier
            
        Returns:
            Current trade state
            
        Raises:
            TradeNotFoundError: If trade does not exist
        """
        trade_record = self._get_trade_record(trade_id)
        return trade_record.current_state
