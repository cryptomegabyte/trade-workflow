"""Data models for trades, history entries, and related structures."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .enums import ActionType, Direction, Style, TradeState


class Trade(BaseModel):
    """Immutable trade data model.
    
    Represents a forward contract with all required fields and validation rules.
    """

    trading_entity: str = Field(..., min_length=1, description="Legal entity conducting the trade")
    counterparty: str = Field(..., min_length=1, description="Entity on the other side")
    direction: Direction = Field(..., description="Buy or Sell")
    style: Style = Field(..., description="Contract style (Forward)")
    notional_currency: str = Field(
        ..., min_length=3, max_length=3, description="ISO 4217 currency code"
    )
    notional_amount: Decimal = Field(..., gt=0, description="Size of the trade")
    underlying: list[str] = Field(
        ..., min_length=1, description="Combination of eligible currencies"
    )
    trade_date: date = Field(..., description="When trade is initiated")
    value_date: date = Field(..., description="When trade value is realized")
    delivery_date: date = Field(..., description="When assets are delivered")
    strike: Optional[Decimal] = Field(
        None, description="Agreed rate (only available after execution)"
    )

    model_config = {"frozen": True}

    @field_validator("notional_currency")
    @classmethod
    def validate_currency_format(cls, v: str) -> str:
        """Validate currency code format (3 uppercase letters)."""
        if not v.isupper():
            raise ValueError(f"Currency code must be uppercase: {v}")
        if not v.isalpha():
            raise ValueError(f"Currency code must be alphabetic: {v}")
        return v

    @field_validator("underlying")
    @classmethod
    def validate_underlying_format(cls, v: list[str]) -> list[str]:
        """Validate underlying currencies format."""
        for currency in v:
            if len(currency) != 3:
                raise ValueError(f"Invalid currency code in underlying: {currency}")
            if not currency.isupper():
                raise ValueError(f"Currency code must be uppercase: {currency}")
            if not currency.isalpha():
                raise ValueError(f"Currency code must be alphabetic: {currency}")
        return v

    @model_validator(mode="after")
    def validate_dates_order(self) -> "Trade":
        """Validate that dates are in correct order: trade_date ≤ value_date ≤ delivery_date."""
        if not (self.trade_date <= self.value_date <= self.delivery_date):
            raise ValueError(
                f"Dates must be ordered: trade_date ({self.trade_date}) <= "
                f"value_date ({self.value_date}) <= delivery_date ({self.delivery_date})"
            )
        return self

    @model_validator(mode="after")
    def validate_notional_in_underlying(self) -> "Trade":
        """Validate that notional currency is part of underlying currencies."""
        if self.notional_currency not in self.underlying:
            raise ValueError(
                f"Notional currency {self.notional_currency} must be part of "
                f"underlying {self.underlying}"
            )
        return self


class ExecutionConfirmation(BaseModel):
    """Details of trade execution used when booking a trade."""

    execution_time: datetime = Field(..., description="When the trade was executed")
    strike: Decimal = Field(..., gt=0, description="Executed strike price")
    confirmation_id: str = Field(..., min_length=1, description="Execution confirmation ID")

    model_config = {"frozen": True}


class HistoryEntry(BaseModel):
    """Immutable audit log entry recording an action on a trade.
    
    Each entry captures the complete context of what happened, who did it,
    and when it occurred.
    """

    timestamp: datetime = Field(..., description="When the action occurred")
    user_id: str = Field(..., min_length=1, description="Who performed the action")
    action: ActionType = Field(..., description="What action was performed")
    from_state: TradeState = Field(..., description="State before transition")
    to_state: TradeState = Field(..., description="State after transition")
    version: int = Field(..., ge=0, description="Trade version after this action")
    changes: Optional[dict[str, tuple[Any, Any]]] = Field(
        None, description="Field changes in format {field: (old_value, new_value)}"
    )

    model_config = {"frozen": True}


class TradeVersion(BaseModel):
    """A versioned snapshot of trade data.
    
    Used to track how trade details change over time.
    """

    version: int = Field(..., ge=0, description="Version number")
    trade: Trade = Field(..., description="Trade data at this version")
    created_at: datetime = Field(..., description="When this version was created")
    created_by: str = Field(..., min_length=1, description="Who created this version")

    model_config = {"frozen": True}


class TradeRecord(BaseModel):
    """Internal record storing complete trade information.
    
    This is the internal storage format used by TradeManager.
    """

    trade_id: str = Field(..., min_length=1, description="Unique trade identifier")
    current_state: TradeState = Field(..., description="Current workflow state")
    current_version: int = Field(..., ge=0, description="Current version number")
    requester_id: str = Field(..., min_length=1, description="User who submitted the trade")
    versions: list[TradeVersion] = Field(
        ..., min_length=1, description="All versions of trade data"
    )
    created_at: datetime = Field(..., description="When the trade was created")

    def get_current_trade(self) -> Trade:
        """Get the current version of the trade."""
        return self.versions[self.current_version].trade

    def get_trade_at_version(self, version: int) -> Trade:
        """Get trade data at a specific version."""
        if version < 0 or version >= len(self.versions):
            raise IndexError(f"Invalid version {version}, must be 0-{len(self.versions) - 1}")
        return self.versions[version].trade
