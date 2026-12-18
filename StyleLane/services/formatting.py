"""Currency and display formatting helpers for StyleLane."""

from typing import Union


def format_inr(value: Union[int, float, str, None], decimals: int = 2) -> str:
    """Format a numeric amount in Indian Rupees (INR) using the Indian numbering system.

    Examples:
        125000 -> '₹1,25,000.00'
        1234567.5 -> '₹12,34,567.50'
        249 -> '₹249.00'
    """
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0.0

    negative = amount < 0
    decimals = max(0, int(decimals))
    fixed = f"{abs(amount):.{decimals}f}"

    if "." in fixed:
        int_part, dec_part = fixed.split(".", 1)
    else:
        int_part, dec_part = fixed, ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last_three = int_part[-3:]
        remaining = int_part[:-3]
        chunks = []
        while len(remaining) > 2:
            chunks.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            chunks.append(remaining)
        grouped = ",".join(reversed(chunks)) + "," + last_three

    prefix = "-₹" if negative else "₹"
    if decimals > 0:
        return f"{prefix}{grouped}.{dec_part}"
    return f"{prefix}{grouped}"
