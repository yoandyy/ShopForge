"""Caption and hashtag helpers for ShopForge.

Captions are kept separate from the script so they can evolve for TikTok,
Instagram Reels, YouTube Shorts, or other platforms later.
"""

from product_input import ProductInput


def build_caption(product: ProductInput, script: str) -> str:
    """Create a short social caption for the product video."""
    benefit = product.key_benefit or product.angle
    return (
        f"{product.name} could be a strong pick for {product.audience}. "
        f"The angle: {benefit}. Check the details before you buy: {product.url}"
    )


def build_hashtags(product: ProductInput) -> list[str]:
    """Create a beginner-friendly set of TikTok-style hashtags."""
    words = [word.strip("#,. ").lower() for word in product.name.split()]
    product_tags = [f"#{word}" for word in words if word]

    return [
        "#TikTokShop",
        "#AffiliateFinds",
        "#ProductReview",
        "#ShopForge",
        *product_tags[:3],
    ]
