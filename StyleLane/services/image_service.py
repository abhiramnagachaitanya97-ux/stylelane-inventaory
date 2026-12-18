"""Automatic product image matching and placeholder resolution."""

PLACEHOLDER_IMAGE_URL = "/static/images/placeholder-product.svg"

# Ordered keyword rules checked against product name first for precise matches
NAME_KEYWORD_IMAGES: list[tuple[tuple[str, ...], str]] = [
    (("trench", "coat", "parka", "overcoat", "jacket", "windbreaker"), "/static/images/catalog/trench-coat.svg"),
    (("dress", "gown", "midi", "maxi", "sundress"), "/static/images/catalog/silk-dress.svg"),
    (("denim", "jeans", "selvedge", "trouser", "chino", "pant"), "/static/images/catalog/indigo-denim.svg"),
    (("shirt", "blouse", "polo", "linen", "oxford", "button-down"), "/static/images/catalog/resort-shirt.svg"),
    (("knit", "sweater", "pullover", "cardigan", "merino", "crewneck", "tee"), "/static/images/catalog/knit-top.svg"),
    (("boot", "shoe", "sneaker", "loafer", "heel", "sandal", "footwear"), "/static/images/catalog/chelsea-boots.svg"),
    (("scarf", "shawl", "muffler", "wrap"), "/static/images/catalog/cashmere-scarf.svg"),
    (("tote", "bag", "handbag", "backpack", "purse", "wallet", "belt"), "/static/images/catalog/leather-tote.svg"),
    (("active", "hoodie", "jogger", "track", "legging", "gym", "yoga"), "/static/images/catalog/activewear.svg"),
    (("blazer", "suit", "tuxedo", "waistcoat", "formal"), "/static/images/catalog/formalwear.svg"),
]

CATEGORY_IMAGES: dict[str, str] = {
    "outerwear": "/static/images/catalog/trench-coat.svg",
    "dresses": "/static/images/catalog/silk-dress.svg",
    "denim": "/static/images/catalog/indigo-denim.svg",
    "tops": "/static/images/catalog/knit-top.svg",
    "footwear": "/static/images/catalog/chelsea-boots.svg",
    "accessories": "/static/images/catalog/leather-tote.svg",
    "activewear": "/static/images/catalog/activewear.svg",
    "formalwear": "/static/images/catalog/formalwear.svg",
}


def resolve_product_image(name: str = "", category: str = "", image_url: str = "") -> str:
    """Return uploaded image URL if set, else auto-match by product name/category, else placeholder."""
    cleaned_url = (image_url or "").strip()
    if cleaned_url:
        return cleaned_url

    lower_name = (name or "").strip().lower()
    for keywords, asset_path in NAME_KEYWORD_IMAGES:
        if any(kw in lower_name for kw in keywords):
            return asset_path

    lower_cat = (category or "").strip().lower()
    if lower_cat in CATEGORY_IMAGES:
        return CATEGORY_IMAGES[lower_cat]

    return PLACEHOLDER_IMAGE_URL


def get_image_source_meta(name: str = "", category: str = "", image_url: str = "") -> dict:
    """Describe the resolved image URL and its source type ('s3', 'uploaded', 'auto', 'placeholder')."""
    cleaned_url = (image_url or "").strip()
    if cleaned_url:
        if cleaned_url.startswith("http://") or cleaned_url.startswith("https://"):
            return {"url": cleaned_url, "source": "s3", "label": "Amazon S3"}
        return {"url": cleaned_url, "source": "uploaded", "label": "Uploaded Image"}

    resolved = resolve_product_image(name=name, category=category, image_url="")
    if resolved == PLACEHOLDER_IMAGE_URL:
        return {"url": resolved, "source": "placeholder", "label": "Placeholder"}
    return {"url": resolved, "source": "auto", "label": "Auto-Matched"}
