"""Validators for business rules and authorization checks."""

from datetime import date
from typing import Any

from .enums import ActionType, TradeState
from .exceptions import (
    InvalidCurrencyError,
    InvalidDateOrderError,
    InvalidUnderlyingError,
    RequesterCannotApproveError,
    UnauthorizedActionError,
)

# ISO 4217 currency codes (common currencies)
VALID_CURRENCIES = {
    "AED", "AFN", "ALL", "AMD", "ANG", "AOA", "ARS", "AUD", "AWG", "AZN",
    "BAM", "BBD", "BDT", "BGN", "BHD", "BIF", "BMD", "BND", "BOB", "BRL",
    "BSD", "BTN", "BWP", "BYN", "BZD", "CAD", "CDF", "CHF", "CLP", "CNY",
    "COP", "CRC", "CUP", "CVE", "CZK", "DJF", "DKK", "DOP", "DZD", "EGP",
    "ERN", "ETB", "EUR", "FJD", "FKP", "FOK", "GBP", "GEL", "GGP", "GHS",
    "GIP", "GMD", "GNF", "GTQ", "GYD", "HKD", "HNL", "HRK", "HTG", "HUF",
    "IDR", "ILS", "IMP", "INR", "IQD", "IRR", "ISK", "JEP", "JMD", "JOD",
    "JPY", "KES", "KGS", "KHR", "KID", "KMF", "KRW", "KWD", "KYD", "KZT",
    "LAK", "LBP", "LKR", "LRD", "LSL", "LYD", "MAD", "MDL", "MGA", "MKD",
    "MMK", "MNT", "MOP", "MRU", "MUR", "MVR", "MWK", "MXN", "MYR", "MZN",
    "NAD", "NGN", "NIO", "NOK", "NPR", "NZD", "OMR", "PAB", "PEN", "PGK",
    "PHP", "PKR", "PLN", "PYG", "QAR", "RON", "RSD", "RUB", "RWF", "SAR",
    "SBD", "SCR", "SDG", "SEK", "SGD", "SHP", "SLE", "SLL", "SOS", "SRD",
    "SSP", "STN", "SYP", "SZL", "THB", "TJS", "TMT", "TND", "TOP", "TRY",
    "TTD", "TVD", "TWD", "TZS", "UAH", "UGX", "USD", "UYU", "UZS", "VES",
    "VND", "VUV", "WST", "XAF", "XCD", "XDR", "XOF", "XPF", "YER", "ZAR",
    "ZMW", "ZWL"
}


def validate_currency(currency: str) -> None:
    """Validate that a currency code is valid ISO 4217.
    
    Args:
        currency: Three-letter currency code (e.g., "USD", "EUR")
        
    Raises:
        InvalidCurrencyError: If currency code is invalid
    """
    if not currency:
        raise InvalidCurrencyError("Currency code cannot be empty")
    
    if len(currency) != 3:
        raise InvalidCurrencyError(f"Currency code must be 3 characters: {currency}")
    
    if not currency.isupper():
        raise InvalidCurrencyError(f"Currency code must be uppercase: {currency}")
    
    if not currency.isalpha():
        raise InvalidCurrencyError(f"Currency code must be alphabetic: {currency}")
    
    if currency not in VALID_CURRENCIES:
        raise InvalidCurrencyError(
            f"Invalid ISO 4217 currency code: {currency}. "
            f"Must be one of the supported currencies."
        )


def validate_dates(trade_date: date, value_date: date, delivery_date: date) -> None:
    """Validate that dates are in correct order.
    
    Args:
        trade_date: When trade is initiated
        value_date: When trade value is realized
        delivery_date: When assets are delivered
        
    Raises:
        InvalidDateOrderError: If dates are not in correct order
    """
    if not (trade_date <= value_date <= delivery_date):
        raise InvalidDateOrderError(
            f"Dates must be ordered: trade_date ({trade_date}) <= "
            f"value_date ({value_date}) <= delivery_date ({delivery_date})"
        )


def validate_underlying(notional_currency: str, underlying: list[str]) -> None:
    """Validate that notional currency is part of underlying currencies.
    
    Args:
        notional_currency: The notional currency code
        underlying: List of underlying currency codes
        
    Raises:
        InvalidUnderlyingError: If notional currency is not in underlying
    """
    if notional_currency not in underlying:
        raise InvalidUnderlyingError(
            f"Notional currency {notional_currency} must be part of "
            f"underlying currencies {underlying}"
        )


def validate_trade_data(trade_data: dict[str, Any]) -> None:
    """Validate complete trade data against all business rules.
    
    Args:
        trade_data: Dictionary containing all trade fields
        
    Raises:
        ValidationError: If any validation rule fails
    """
    # Currency validation
    if "notional_currency" in trade_data:
        validate_currency(trade_data["notional_currency"])
    
    # Underlying currencies validation
    if "underlying" in trade_data:
        for currency in trade_data["underlying"]:
            validate_currency(currency)
    
    # Date validation
    if all(k in trade_data for k in ["trade_date", "value_date", "delivery_date"]):
        validate_dates(
            trade_data["trade_date"],
            trade_data["value_date"],
            trade_data["delivery_date"]
        )
    
    # Notional in underlying validation
    if "notional_currency" in trade_data and "underlying" in trade_data:
        validate_underlying(trade_data["notional_currency"], trade_data["underlying"])


def validate_authorization(
    action: ActionType,
    user_id: str,
    requester_id: str,
    current_state: TradeState
) -> None:
    """Validate that user is authorized to perform the action.
    
    Authorization Rules:
    - Submit: Anyone (they become the requester)
    - Accept: Only approvers (not the requester)
    - Update: Only approvers (not the requester)
    - Approve: Only the original requester
    - SendToExecute: Only approvers
    - Book: Anyone (requester or approver)
    - Cancel: Anyone (requester or approver)
    
    Args:
        action: The action being performed
        user_id: User attempting the action
        requester_id: Original requester of the trade
        current_state: Current state of the trade
        
    Raises:
        UnauthorizedActionError: If user is not authorized
        RequesterCannotApproveError: If requester tries to approve their own trade
    """
    # Submit - anyone can submit (they become requester)
    if action == ActionType.SUBMIT:
        return
    
    # Accept - only approvers (not requester)
    if action == ActionType.ACCEPT:
        if user_id == requester_id:
            raise RequesterCannotApproveError(
                f"Requester {user_id} cannot accept their own trade. "
                "An approver must accept it."
            )
        return
    
    # Update - only approvers (not requester)
    if action == ActionType.UPDATE:
        if user_id == requester_id:
            raise UnauthorizedActionError(
                f"Requester {user_id} cannot update the trade. "
                "Only an approver can update it."
            )
        return
    
    # Approve (reapproval after update) - only original requester
    if action == ActionType.APPROVE:
        if user_id != requester_id:
            raise UnauthorizedActionError(
                f"Only the original requester {requester_id} can reapprove the trade. "
                f"User {user_id} is not authorized."
            )
        return
    
    # SendToExecute - only approvers
    if action == ActionType.SEND_TO_EXECUTE:
        if user_id == requester_id:
            raise UnauthorizedActionError(
                f"Requester {user_id} cannot send to execute. "
                "An approver must perform this action."
            )
        return
    
    # Book and Cancel - anyone can do these
    if action in (ActionType.BOOK, ActionType.CANCEL):
        return
