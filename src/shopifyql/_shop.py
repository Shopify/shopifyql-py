import re

_MYSHOPIFY_SUFFIX = ".myshopify.com"
_SHOP_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")


def normalize_shop(shop: str) -> str:
    """
    Return the shop name for a shop name or a ``*.myshopify.com`` host.

    Every Shopify URL the SDK builds starts with ``https://<shop>.myshopify.com``. The
    shop must therefore be a single DNS label, or the access token and the OAuth
    secret can be sent to another host.

    Raises:
        ValueError: If ``shop`` is not a valid shop name or myshopify.com host
    """
    if isinstance(shop, str) and shop.isascii():
        name = shop.lower().removesuffix(_MYSHOPIFY_SUFFIX)
        if _SHOP_NAME.fullmatch(name):
            return name
    raise ValueError(
        f"Invalid Shopify shop {shop!r}: expected a shop name such as 'my-shop' "
        "or a host such as 'my-shop.myshopify.com'"
    )
