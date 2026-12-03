import pytest
from shopifyql._shop import normalize_shop
from shopifyql.client import ShopifyQLClient

EVIL_SHOPS = [
    "evil.example/#",
    "evil.example",
    "evil.example/?",
    "evil.example:8443/#",
    "shop/evil",
    "shop#",
    "shop?x=1",
    "shop@evil.example",
    "shop:443",
    "shop.evil.myshopify.com",
    "shop.myshopify.com.evil.example",
    "shop.myshopify.com/",
    "https://shop.myshopify.com",
    "-shop",
    "a" * 61,
    "shop\n",
    "shop\r\nHost: evil.example",
    " shop",
    "sh op",
    "shop_name",
    "shop\u212a",
    "\uff53hop",
    "",
    ".myshopify.com",
    None,
    123,
    b"shop",
]


@pytest.mark.parametrize(
    ("shop", "name"),
    [
        ("my-shop", "my-shop"),
        ("s", "s"),
        ("0shop", "0shop"),
        ("MY-SHOP", "my-shop"),
        ("my-shop.myshopify.com", "my-shop"),
        ("My-Shop.MyShopify.com", "my-shop"),
        ("a" * 60, "a" * 60),
        (("a" * 60) + ".myshopify.com", "a" * 60),
    ],
)
def test_normalize_shop_accepts_a_shop_name_or_myshopify_host(shop, name):
    assert normalize_shop(shop) == name


@pytest.mark.parametrize("shop", EVIL_SHOPS)
def test_normalize_shop_rejects_everything_else(shop):
    with pytest.raises(ValueError, match="Invalid Shopify shop"):
        normalize_shop(shop)


def test_client_url_uses_the_shop_name():
    client = ShopifyQLClient(shop="my-shop.myshopify.com", access_token="tok")
    assert client.url == "https://my-shop.myshopify.com/admin/api/2025-10/graphql.json"


@pytest.mark.parametrize("shop", EVIL_SHOPS)
def test_client_rejects_an_invalid_shop_and_sends_nothing(shop, wire):
    with pytest.raises(ValueError, match="Invalid Shopify shop"):
        ShopifyQLClient(shop=shop, access_token="shpat_secret")

    assert wire.sent == []


def test_client_sends_the_token_only_to_the_shop_host(wire):
    client = ShopifyQLClient(shop="good-shop", access_token="shpat_secret")

    client.graphql_query("{ shop { name } }")

    assert wire.hosts() == ["good-shop.myshopify.com"]
    assert wire.sent[0].headers["X-Shopify-Access-Token"] == "shpat_secret"


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize("in_context", [False, True])
def test_client_does_not_follow_a_redirect_with_the_token(status, in_context, wire):
    wire.responses["redirector.myshopify.com"] = (
        status,
        {"Location": "https://evil.example/collect"},
        "",
    )
    client = ShopifyQLClient(shop="redirector", access_token="shpat_secret")

    with pytest.raises(ValueError, match="does not follow redirects"):
        if in_context:
            with client:
                client.graphql_query("{ shop { name } }")
        else:
            client.graphql_query("{ shop { name } }")

    assert wire.hosts() == ["redirector.myshopify.com"]
