"""Optional OpenAI-powered script generation for ShopForge.

The MVP works without AI. This module is only used when the user runs
ShopForge with the --ai flag and has OPENAI_API_KEY set in the environment.
"""

import json

from config import OPENAI_API_KEY, OPENAI_MODEL
from product_input import ProductInput


def generate_ai_script_package(product: ProductInput) -> dict[str, object]:
    """Create hooks, script, caption, and hashtags with the OpenAI API."""
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    try:
        from openai import OpenAI
    except ImportError as error:
        raise RuntimeError("The openai package is not installed. Run: pip install -r requirements.txt") from error

    client = OpenAI(api_key=OPENAI_API_KEY)
    prompt = build_prompt(product)

    response = client.responses.create(
        model=OPENAI_MODEL,
        input=prompt,
    )

    return parse_ai_response(response.output_text)


def build_prompt(product: ProductInput) -> str:
    """Build a strict prompt that asks for JSON output only."""
    return f"""
You are writing a TikTok Shop affiliate video draft for ShopForge.

Return only valid JSON with this shape:
{{
  "hooks": ["hook 1", "hook 2", "hook 3"],
  "script": "A natural 30-second TikTok script.",
  "caption": "A short caption with the product URL.",
  "hashtags": ["#TagOne", "#TagTwo"]
}}

Rules:
- Do not claim the creator personally used the product unless the input says so.
- Do not invent discounts, shipping claims, medical claims, income claims, or guarantees.
- Keep the tone direct, practical, and sales-friendly.
- Make the script easy to read out loud.
- Do not auto-post anything.

Product name: {product.name}
Category: {product.category}
Product URL: {product.url}
Target audience: {product.audience}
Selling angle: {product.angle}
Price: {product.price}
Commission rate: {product.commission_rate}
Key benefit: {product.key_benefit}
Pain point: {product.pain_point}
Proof point: {product.proof}
Call to action: {product.cta}
""".strip()


def parse_ai_response(response_text: str) -> dict[str, object]:
    """Parse and lightly validate the JSON returned by the model."""
    data = json.loads(response_text)

    required_keys = {"hooks", "script", "caption", "hashtags"}
    missing_keys = required_keys.difference(data)
    if missing_keys:
        missing = ", ".join(sorted(missing_keys))
        raise ValueError(f"AI response is missing: {missing}")

    if len(data["hooks"]) != 3:
        raise ValueError("AI response must include exactly 3 hooks.")

    return data
