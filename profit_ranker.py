"""Profit scoring helpers for ShopForge.

These estimates are directional, not guarantees. They help compare products
before spending time making videos for each one.
"""

import re

from product_input import ProductInput


def parse_money(value: str) -> float | None:
    """Convert values like '$89' or '24 dollars' into a number."""
    match = re.search(r"\d+(?:\.\d+)?", value.replace(",", ""))
    return float(match.group()) if match else None


def parse_percent(value: str) -> float | None:
    """Convert values like '15%' or '0.15' into a decimal rate."""
    if not value:
        return None
    cleaned = value.strip().replace("%", "")
    try:
        number = float(cleaned)
    except ValueError:
        return None
    return number / 100 if number > 1 else number


def parse_number(value: str) -> float | None:
    """Convert a plain number string into a float."""
    if not value:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def estimate_profit(product: ProductInput) -> float | None:
    """Estimate profit from views, click rate, conversion rate, price, and commission."""
    price = parse_money(product.price)
    commission_rate = parse_percent(product.commission_rate)
    views = parse_number(product.estimated_views)
    ctr = parse_percent(product.estimated_ctr)
    conversion_rate = parse_percent(product.estimated_conversion_rate)

    values = [price, commission_rate, views, ctr, conversion_rate]
    if any(value is None for value in values):
        return None

    clicks = views * ctr
    sales = clicks * conversion_rate
    commission_per_sale = price * commission_rate
    return round(sales * commission_per_sale, 2)


def format_profit_score(product: ProductInput) -> str:
    """Return a human-friendly score for files and tracker rows."""
    estimate = estimate_profit(product)
    if estimate is None:
        return ""
    return f"${estimate:.2f}"


def build_profit_note(product: ProductInput) -> str:
    """Create a short scoring note for the product output folder."""
    estimate = estimate_profit(product)
    if estimate is None:
        return (
            "Profit score not calculated.\n"
            "Add price, commission_rate, estimated_views, estimated_ctr, "
            "and estimated_conversion_rate to calculate it.\n"
        )

    return (
        "Estimated Profit Score\n\n"
        f"Category: {product.category or 'Uncategorized'}\n"
        f"Price: {product.price}\n"
        f"Commission rate: {product.commission_rate}\n"
        f"Estimated views: {product.estimated_views}\n"
        f"Estimated CTR: {product.estimated_ctr}\n"
        f"Estimated conversion rate: {product.estimated_conversion_rate}\n"
        f"Estimated profit: ${estimate:.2f}\n\n"
        "Formula: views x click rate x conversion rate x price x commission rate\n"
    )
