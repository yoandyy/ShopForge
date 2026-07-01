"""TikTok script generation for ShopForge.

The MVP uses simple templates so the app works without paid APIs.
Later, this module can call an AI model using an API key from config.py.
"""

from product_input import ProductInput, get_product_domain


def generate_hooks(product: ProductInput) -> list[str]:
    """Create three short TikTok hooks for the product."""
    benefit = product.key_benefit or product.angle
    pain_point = product.pain_point or f"trying to get {product.angle}"

    return [
        f"Stop scrolling if you are {product.audience} and want {product.angle}.",
        f"If you are tired of {pain_point}, look at {product.name}.",
        f"I found a simple product that helps with {benefit}: {product.name}.",
        f"Before you buy more gear, take a quick look at {product.name}.",
    ][:3]


def generate_tiktok_script(product: ProductInput) -> str:
    """Create a simple 30-second TikTok affiliate script."""
    domain = get_product_domain(product.url)
    pain_point = product.pain_point or "buying products that look good online but do not solve the real problem"
    key_benefit = product.key_benefit or product.angle
    proof = product.proof or f"Take a look at the product page on {domain}, compare the details, and make sure it fits what you need."
    price_line = f"\nPrice or offer:\nIt is currently listed around {product.price}, so check the page for the latest price.\n" if product.price else ""
    cta = product.cta or f"If it looks like a match, use the link and check it out here: {product.url}"

    return f"""Hook:
Stop scrolling if you are {product.audience} and want {product.angle}.

Problem:
Most people struggle with {pain_point}.

Product:
This is {product.name}, and it is worth checking out if you care about {product.angle}.

Why it helps:
The main reason I like it is simple: it gives {product.audience} a practical option for {key_benefit}.
{price_line}

Proof point:
{proof}

Close:
{cta}
"""


def generate_script_package(product: ProductInput) -> dict[str, object]:
    """Return every text asset needed for the first video draft."""
    return {
        "hooks": generate_hooks(product),
        "script": generate_tiktok_script(product),
    }
