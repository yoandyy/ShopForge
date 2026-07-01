"""Product input helpers for ShopForge.

This file keeps all user input and product cleanup logic in one place.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import urlparse


@dataclass
class ProductInput:
    """The minimum product details needed to create a video draft."""

    name: str
    url: str
    audience: str
    angle: str
    category: str = ""
    price: str = ""
    commission_rate: str = ""
    estimated_views: str = ""
    estimated_ctr: str = ""
    estimated_conversion_rate: str = ""
    product_image: str = ""
    key_benefit: str = ""
    pain_point: str = ""
    proof: str = ""
    cta: str = ""


def collect_product_input() -> ProductInput:
    """Ask the user for the product details used by the MVP."""
    print("ShopForge TikTok Shop affiliate draft builder\n")

    name = ask_required("Product name: ")
    url = ask_required("Product URL: ")
    audience = ask_required("Target audience: ")
    angle = ask_required("Selling angle: ")
    category = input("Category (optional): ").strip()
    price = input("Price or offer (optional): ").strip()
    commission_rate = input("Commission rate, like 15% (optional): ").strip()
    estimated_views = input("Estimated views (optional): ").strip()
    estimated_ctr = input("Estimated click rate, like 2% (optional): ").strip()
    estimated_conversion_rate = input("Estimated conversion rate, like 3% (optional): ").strip()
    product_image = input("Product image path (optional): ").strip()
    key_benefit = input("Key benefit (optional): ").strip()
    pain_point = input("Pain point (optional): ").strip()
    proof = input("Proof point (optional): ").strip()
    cta = input("Call to action (optional): ").strip()

    return ProductInput(
        name=name,
        url=url,
        audience=audience,
        angle=angle,
        category=category,
        price=price,
        commission_rate=commission_rate,
        estimated_views=estimated_views,
        estimated_ctr=estimated_ctr,
        estimated_conversion_rate=estimated_conversion_rate,
        product_image=product_image,
        key_benefit=key_benefit,
        pain_point=pain_point,
        proof=proof,
        cta=cta,
    )


def create_product_input(
    name: str,
    url: str,
    audience: str,
    angle: str,
    category: str = "",
    price: str = "",
    commission_rate: str = "",
    estimated_views: str = "",
    estimated_ctr: str = "",
    estimated_conversion_rate: str = "",
    product_image: str = "",
    key_benefit: str = "",
    pain_point: str = "",
    proof: str = "",
    cta: str = "",
) -> ProductInput:
    """Build product input from command-line values."""
    return ProductInput(
        name=name.strip(),
        url=url.strip(),
        audience=audience.strip(),
        angle=angle.strip(),
        category=category.strip(),
        price=price.strip(),
        commission_rate=commission_rate.strip(),
        estimated_views=estimated_views.strip(),
        estimated_ctr=estimated_ctr.strip(),
        estimated_conversion_rate=estimated_conversion_rate.strip(),
        product_image=product_image.strip(),
        key_benefit=key_benefit.strip(),
        pain_point=pain_point.strip(),
        proof=proof.strip(),
        cta=cta.strip(),
    )


def validate_product_input(product: ProductInput) -> list[str]:
    """Return a list of missing fields so callers can show friendly errors."""
    errors = []
    if not product.name:
        errors.append("Product name is required.")
    if not product.url:
        errors.append("Product URL is required.")
    if not product.audience:
        errors.append("Target audience is required.")
    if not product.angle:
        errors.append("Selling angle is required.")
    return errors


def load_products_from_csv(csv_path: Path) -> list[ProductInput]:
    """Load product rows for batch draft generation."""
    products = []
    with csv_path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        for row_number, row in enumerate(reader, start=2):
            product = create_product_input(
                name=row.get("name", ""),
                url=row.get("url", ""),
                audience=row.get("audience", ""),
                angle=row.get("angle", ""),
                category=row.get("category", ""),
                price=row.get("price", ""),
                commission_rate=row.get("commission_rate", ""),
                estimated_views=row.get("estimated_views", ""),
                estimated_ctr=row.get("estimated_ctr", ""),
                estimated_conversion_rate=row.get("estimated_conversion_rate", ""),
                product_image=row.get("product_image", ""),
                key_benefit=row.get("key_benefit", ""),
                pain_point=row.get("pain_point", ""),
                proof=row.get("proof", ""),
                cta=row.get("cta", ""),
            )
            errors = validate_product_input(product)
            if errors:
                joined_errors = " ".join(errors)
                raise ValueError(f"Row {row_number}: {joined_errors}")
            products.append(product)
    return products


def ask_required(prompt: str) -> str:
    """Keep asking until the user enters a non-empty answer."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("Please enter a value.")


def make_product_slug(product_name: str) -> str:
    """Convert a product name into a safe folder name."""
    slug = product_name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "untitled-product"


def get_product_domain(product_url: str) -> str:
    """Return the website domain for quick reference in generated copy."""
    parsed = urlparse(product_url)
    return parsed.netloc or "product page"
