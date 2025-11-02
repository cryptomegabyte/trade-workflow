"""Tests for validators module."""

from datetime import date

import pytest

from src.enums import ActionType, TradeState
from src.exceptions import (
    InvalidCurrencyError,
    InvalidDateOrderError,
    InvalidUnderlyingError,
    RequesterCannotApproveError,
    UnauthorizedActionError,
)
from src.validators import (
    validate_authorization,
    validate_currency,
    validate_dates,
    validate_trade_data,
    validate_underlying,
)


class TestValidateCurrency:
    """Tests for currency validation."""

    def test_valid_currencies(self) -> None:
        """Test that valid ISO 4217 currencies pass validation."""
        valid_currencies = ["USD", "EUR", "GBP", "JPY", "CHF"]
        for currency in valid_currencies:
            validate_currency(currency)  # Should not raise

    def test_invalid_currency_code(self) -> None:
        """Test that invalid currency codes raise error."""
        with pytest.raises(InvalidCurrencyError, match="Invalid ISO 4217"):
            validate_currency("XXX")

    def test_lowercase_currency(self) -> None:
        """Test that lowercase currency codes raise error."""
        with pytest.raises(InvalidCurrencyError, match="uppercase"):
            validate_currency("usd")

    def test_wrong_length_currency(self) -> None:
        """Test that currency codes with wrong length raise error."""
        with pytest.raises(InvalidCurrencyError, match="3 characters"):
            validate_currency("US")
        with pytest.raises(InvalidCurrencyError, match="3 characters"):
            validate_currency("USDD")

    def test_numeric_currency(self) -> None:
        """Test that numeric currency codes raise error."""
        with pytest.raises(InvalidCurrencyError, match="alphabetic"):
            validate_currency("U1D")

    def test_empty_currency(self) -> None:
        """Test that empty currency code raises error."""
        with pytest.raises(InvalidCurrencyError, match="cannot be empty"):
            validate_currency("")


class TestValidateDates:
    """Tests for date validation."""

    def test_valid_date_order(self) -> None:
        """Test that correctly ordered dates pass validation."""
        trade_date = date(2025, 11, 1)
        value_date = date(2025, 11, 15)
        delivery_date = date(2025, 12, 1)
        validate_dates(trade_date, value_date, delivery_date)  # Should not raise

    def test_same_dates(self) -> None:
        """Test that same dates pass validation."""
        same_date = date(2025, 11, 1)
        validate_dates(same_date, same_date, same_date)  # Should not raise

    def test_invalid_trade_value_order(self) -> None:
        """Test that trade_date > value_date raises error."""
        trade_date = date(2025, 11, 15)
        value_date = date(2025, 11, 1)
        delivery_date = date(2025, 12, 1)
        with pytest.raises(InvalidDateOrderError, match="must be ordered"):
            validate_dates(trade_date, value_date, delivery_date)

    def test_invalid_value_delivery_order(self) -> None:
        """Test that value_date > delivery_date raises error."""
        trade_date = date(2025, 11, 1)
        value_date = date(2025, 12, 1)
        delivery_date = date(2025, 11, 15)
        with pytest.raises(InvalidDateOrderError, match="must be ordered"):
            validate_dates(trade_date, value_date, delivery_date)


class TestValidateUnderlying:
    """Tests for underlying validation."""

    def test_valid_underlying(self) -> None:
        """Test that notional currency in underlying passes validation."""
        validate_underlying("USD", ["USD", "EUR"])  # Should not raise

    def test_invalid_underlying(self) -> None:
        """Test that notional currency not in underlying raises error."""
        with pytest.raises(InvalidUnderlyingError, match="must be part of"):
            validate_underlying("GBP", ["USD", "EUR"])


class TestValidateTradeData:
    """Tests for complete trade data validation."""

    def test_valid_trade_data(self) -> None:
        """Test that valid trade data passes all validations."""
        trade_data = {
            "trading_entity": "Goldman Sachs",
            "counterparty": "JP Morgan",
            "direction": "Buy",
            "style": "Forward",
            "notional_currency": "USD",
            "notional_amount": 1000000,
            "underlying": ["USD", "EUR"],
            "trade_date": date(2025, 11, 1),
            "value_date": date(2025, 11, 15),
            "delivery_date": date(2025, 12, 1),
        }
        validate_trade_data(trade_data)  # Should not raise

    def test_invalid_currency_in_trade_data(self) -> None:
        """Test that invalid currency in trade data raises error."""
        trade_data = {
            "notional_currency": "XXX",
            "underlying": ["USD", "EUR"],
        }
        with pytest.raises(InvalidCurrencyError):
            validate_trade_data(trade_data)

    def test_invalid_dates_in_trade_data(self) -> None:
        """Test that invalid dates in trade data raise error."""
        trade_data = {
            "trade_date": date(2025, 11, 15),
            "value_date": date(2025, 11, 1),
            "delivery_date": date(2025, 12, 1),
        }
        with pytest.raises(InvalidDateOrderError):
            validate_trade_data(trade_data)


class TestValidateAuthorization:
    """Tests for authorization validation."""

    def test_submit_anyone_can_submit(self) -> None:
        """Test that anyone can submit a trade."""
        validate_authorization(
            ActionType.SUBMIT, "user1", "user1", TradeState.DRAFT
        )  # Should not raise

    def test_accept_approver_can_accept(self) -> None:
        """Test that approver (not requester) can accept."""
        validate_authorization(
            ActionType.ACCEPT, "user2", "user1", TradeState.PENDING_APPROVAL
        )  # Should not raise

    def test_accept_requester_cannot_accept(self) -> None:
        """Test that requester cannot accept their own trade."""
        with pytest.raises(RequesterCannotApproveError, match="cannot accept their own"):
            validate_authorization(
                ActionType.ACCEPT, "user1", "user1", TradeState.PENDING_APPROVAL
            )

    def test_update_approver_can_update(self) -> None:
        """Test that approver can update."""
        validate_authorization(
            ActionType.UPDATE, "user2", "user1", TradeState.PENDING_APPROVAL
        )  # Should not raise

    def test_update_requester_cannot_update(self) -> None:
        """Test that requester cannot update."""
        with pytest.raises(UnauthorizedActionError, match="cannot update"):
            validate_authorization(
                ActionType.UPDATE, "user1", "user1", TradeState.PENDING_APPROVAL
            )

    def test_approve_requester_can_reapprove(self) -> None:
        """Test that original requester can reapprove."""
        validate_authorization(
            ActionType.APPROVE, "user1", "user1", TradeState.NEEDS_REAPPROVAL
        )  # Should not raise

    def test_approve_approver_cannot_reapprove(self) -> None:
        """Test that approver cannot reapprove (only requester can)."""
        with pytest.raises(UnauthorizedActionError, match="Only the original requester"):
            validate_authorization(
                ActionType.APPROVE, "user2", "user1", TradeState.NEEDS_REAPPROVAL
            )

    def test_send_to_execute_approver_can(self) -> None:
        """Test that approver can send to execute."""
        validate_authorization(
            ActionType.SEND_TO_EXECUTE, "user2", "user1", TradeState.APPROVED
        )  # Should not raise

    def test_send_to_execute_requester_cannot(self) -> None:
        """Test that requester cannot send to execute."""
        with pytest.raises(UnauthorizedActionError, match="cannot send to execute"):
            validate_authorization(
                ActionType.SEND_TO_EXECUTE, "user1", "user1", TradeState.APPROVED
            )

    def test_book_anyone_can_book(self) -> None:
        """Test that anyone can book a trade."""
        validate_authorization(
            ActionType.BOOK, "user1", "user1", TradeState.SENT_TO_COUNTERPARTY
        )
        validate_authorization(
            ActionType.BOOK, "user2", "user1", TradeState.SENT_TO_COUNTERPARTY
        )

    def test_cancel_anyone_can_cancel(self) -> None:
        """Test that anyone can cancel a trade."""
        validate_authorization(
            ActionType.CANCEL, "user1", "user1", TradeState.PENDING_APPROVAL
        )
        validate_authorization(
            ActionType.CANCEL, "user2", "user1", TradeState.PENDING_APPROVAL
        )
