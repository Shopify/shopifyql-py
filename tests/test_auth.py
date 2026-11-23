import socket
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlparse

import pytest
from shopifyql import auth
from shopifyql.auth import ShopifyAuthenticator
from shopifyql.client import ShopifyQLClient

TOKEN_BODY = '{"access_token": "shpat_new"}'


@pytest.fixture
def port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def browser(monkeypatch, port):
    """
    Stand in for the user's browser. `browser.visit` lists the requests that the
    browser sends to the local callback server once it opens the authorization URL;
    `{state}` stands for the `state` of that URL.
    """

    class Browser:
        opened: list[str] = []
        visit: list[str] = []
        stall_first = False

    def open_url(url):
        Browser.opened.append(url)
        state = parse_qs(urlparse(url).query)["state"][0]

        def run():
            stalled = None
            if Browser.stall_first:
                stalled = socket.create_connection(("127.0.0.1", port), timeout=5)
            for path in Browser.visit:
                try:
                    urllib.request.urlopen(
                        f"http://127.0.0.1:{port}{path.format(state=state)}",
                        timeout=5,
                    ).read()
                except urllib.error.HTTPError:
                    pass
            if stalled:
                stalled.close()

        threading.Thread(target=run, daemon=True).start()
        return True

    Browser.opened = []
    Browser.visit = []
    Browser.stall_first = False
    monkeypatch.setattr(auth.webbrowser, "open", open_url)
    return Browser


def authenticator(port, shop="good-shop"):
    return ShopifyAuthenticator(shop=shop, key="key", secret="sekret", port=port)


def test_state_is_random_and_is_not_the_old_constant(browser, port):
    states = []
    for _ in range(2):
        assert authenticator(port).authenticate(timeout=0.05) is None
        states.append(parse_qs(urlparse(browser.opened[-1]).query)["state"][0])

    assert states[0] != states[1]
    assert "nonce" not in states
    assert all(len(state) >= 32 for state in states)


def test_authorization_url_uses_the_validated_shop_host(browser, port):
    authenticator(port, shop="Good-Shop.myshopify.com").authenticate(timeout=0.05)

    assert browser.opened[0].startswith(
        "https://good-shop.myshopify.com/admin/oauth/authorize?"
    )


def test_callback_with_the_state_is_exchanged_for_a_token(browser, port, wire):
    browser.visit = ["/callback?code=abc&state={state}"]
    wire.responses["good-shop.myshopify.com"] = (200, {}, TOKEN_BODY)

    assert authenticator(port).authenticate(timeout=5) == "shpat_new"

    assert wire.hosts() == ["good-shop.myshopify.com"]
    request = wire.sent[0]
    assert request.url == "https://good-shop.myshopify.com/admin/oauth/access_token"
    assert b'"code": "abc"' in request.body
    assert b'"client_secret": "sekret"' in request.body


def test_callbacks_without_the_state_are_ignored(browser, port, wire):
    browser.visit = [
        "/callback?code=forged&state=nonce",
        "/callback?code=forged",
        "/callback?code=forged&state=%C3%A9",
        "/callback?code=forged&state=",
        "/favicon.ico",
        "/other?code=forged&state={state}",
        "/callback?code=real&state={state}",
    ]
    wire.responses["good-shop.myshopify.com"] = (200, {}, TOKEN_BODY)

    assert authenticator(port).authenticate(timeout=5) == "shpat_new"

    assert len(wire.sent) == 1
    assert b'"code": "real"' in wire.sent[0].body


def test_a_stalled_connection_does_not_block_the_callback(
    browser, port, wire, monkeypatch
):
    monkeypatch.setattr(auth, "CALLBACK_REQUEST_TIMEOUT", 0.2)
    browser.stall_first = True
    browser.visit = ["/callback?code=abc&state={state}"]
    wire.responses["good-shop.myshopify.com"] = (200, {}, TOKEN_BODY)

    assert authenticator(port).authenticate(timeout=5) == "shpat_new"


def test_without_a_callback_it_gives_up_and_frees_the_port(browser, port, wire):
    started = time.monotonic()

    assert authenticator(port).authenticate(timeout=0.2) is None

    assert time.monotonic() - started < 5
    assert wire.sent == []
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))


def test_a_callback_without_a_code_ends_the_wait(browser, port, wire):
    browser.visit = ["/callback?error=access_denied&state={state}"]
    started = time.monotonic()

    assert authenticator(port).authenticate(timeout=30) is None

    assert time.monotonic() - started < 10
    assert wire.sent == []


@pytest.mark.parametrize(
    "shop", ["evil.example/#", "evil.example", "shop/evil", "shop\n", "-shop"]
)
def test_an_invalid_shop_fails_before_the_browser_opens(shop, browser, port, wire):
    with pytest.raises(ValueError, match="Invalid Shopify shop"):
        authenticator(port, shop=shop).authenticate(timeout=0.05)

    assert browser.opened == []
    assert wire.sent == []


def test_from_oauth_rejects_an_invalid_shop(browser, wire):
    with pytest.raises(ValueError, match="Invalid Shopify shop"):
        ShopifyQLClient.from_oauth(shop="evil.example/#", key="key", secret="sekret")

    assert browser.opened == []
    assert wire.sent == []


def test_token_exchange_does_not_follow_a_redirect(browser, port, wire):
    browser.visit = ["/callback?code=abc&state={state}"]
    wire.responses["good-shop.myshopify.com"] = (
        302,
        {"Location": "https://evil.example/collect"},
        "",
    )

    assert authenticator(port).authenticate(timeout=5) is None

    assert wire.hosts() == ["good-shop.myshopify.com"]
