"""Tests for Trade model."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.enums import Direction, Style
from src.models import Trade


class TestTradeValidation:
    """Tests for Trade model validation."""

    def test_valid_trade(self) -> None:
        """Test that a valid trade passes validation."""
        trade = Trade(
            trading_entity="Goldman Sachs",
            counterparty="JP Morgan",
            direction=Direction.BUY,
            style=Style.FORWARD,
            notional_currency="USD",
            notional_amount=Decimal("1000000"),
            underlying=["USD", "EUR"],
            trade_date=date(2025, 11, 1),
            value_date=date(2025, 11, 15),
            delivery_date=date(2025, 12, 1),
        )
        assert trade.notional_currency == "USD"
        assert trade.notional_amount == Decimal("1000000")

    def test_trade_with_strike(self) -> None:
        """Test trade with strike price."""
        trade = Trade(
            trading_entity="Goldman Sachs",
            counterparty="JP Morgan",
            direction=Direction.BUY,
            style=Style.FORWARD,
            notional_currency="USD",
            notional_amount=Decimal("1000000"),
            underlying=["USD", "EUR"],
            trade_date=date(2025, 11, 1),
            value_date=date(2025, 11, 15),
            delivery_date=date(2025, 12, 1),
            strike=Decimal("1.0850"),
        )
        assert trade.strike == Decimal("1.0850")

    def test_invalid_date_order(self) -> None:
        """Test that invalid date order raises error."""
        with pytest.raises(ValidationError, match="must be ordered"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="USD",
                notional_amount=Decimal("1000000"),
                underlying=["USD", "EUR"],
                trade_date=date(2025, 12, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 11, 1),
            )

    def test_notional_not_in_underlying(self) -> None:
        """Test that notional currency must be in underlying."""
        with pytest.raises(ValidationError, match="must be part of underlying"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="GBP",
                notional_amount=Decimal("1000000"),
                underlying=["USD", "EUR"],
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )

    def test_lowercase_currency(self) -> None:
        """Test that lowercase currency codes raise error."""
        with pytest.raises(ValidationError, match="uppercase"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="usd",
                notional_amount=Decimal("1000000"),
                underlying=["usd", "eur"],
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )

    def test_negative_notional_amount(self) -> None:
        """Test that negative notional amount raises error."""
        with pytest.raises(ValidationError):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="USD",
                notional_amount=Decimal("-1000000"),
                underlying=["USD", "EUR"],
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )

    def test_trade_is_immutable(self) -> None:
        """Test that Trade objects are immutable."""
        trade = Trade(
            trading_entity="Goldman Sachs",
            counterparty="JP Morgan",
            direction=Direction.BUY,
            style=Style.FORWARD,
            notional_currency="USD",
            notional_amount=Decimal("1000000"),
            underlying=["USD", "EUR"],
            trade_date=date(2025, 11, 1),
            value_date=date(2025, 11, 15),
            delivery_date=date(2025, 12, 1),
        )
        
        with pytest.raises(ValidationError):
            trade.notional_amount = Decimal("2000000")  # type: ignore

    def test_non_alphabetic_notional_currency(self) -> None:
        """Test that non-alphabetic notional currency raises error."""
        with pytest.raises(ValidationError, match="must be alphabetic"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="US1",  # Contains number
                notional_amount=Decimal("1000000"),
                underlying=["USD", "EUR"],
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )

    def test_underlying_wrong_length(self) -> None:
        """Test that underlying with wrong length currency raises error."""
        with pytest.raises(ValidationError, match="Invalid currency code in underlying"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="USD",
                notional_amount=Decimal("1000000"),
                underlying=["USD", "EU"],  # EU is only 2 chars
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )

    def test_underlying_non_alphabetic(self) -> None:
        """Test that non-alphabetic underlying currency raises error."""
        with pytest.raises(ValidationError, match="must be alphabetic"):
            Trade(
                trading_entity="Goldman Sachs",
                counterparty="JP Morgan",
                direction=Direction.BUY,
                style=Style.FORWARD,
                notional_currency="USD",
                notional_amount=Decimal("1000000"),
                underlying=["USD", "EU1"],  # Contains number
                trade_date=date(2025, 11, 1),
                value_date=date(2025, 11, 15),
                delivery_date=date(2025, 12, 1),
            )
