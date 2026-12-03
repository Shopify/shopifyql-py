import logging
import os
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from ._shop import normalize_shop

logger = logging.getLogger(__name__)

DEFAULT_AUTO_CLOSE_DELAY = 2
DEFAULT_CALLBACK_TIMEOUT = 300
CALLBACK_REQUEST_TIMEOUT = 10
TOKEN_REQUEST_TIMEOUT = 30
HTML_AUTH_SUCCESS = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Authentication Success</title>
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                margin: 0;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            }}
            .container {{
                background: white;
                padding: 40px;
                border-radius: 10px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                text-align: center;
                max-width: 400px;
            }}
            h1 {{
                color: #2ecc71;
                margin: 0 0 20px 0;
            }}
            #countdown {{
                font-size: 24px;
                font-weight: bold;
                color: #667eea;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Authentication Successful!</h1>
            <p>Closing in <span id="countdown">{auto_close_delay}</span> seconds...</p>
            <p><small>You can return to JupyterLab now</small></p>
        </div>

        <script>
            let seconds = {auto_close_delay};
            const countdownElement = document.getElementById('countdown');

            const interval = setInterval(() => {{
                seconds--;
                countdownElement.textContent = seconds;

                if (seconds <= 0) {{
                    clearInterval(interval);
                    window.close();
                    setTimeout(() => {{
                        window.close();
                    }}, 100);
                    setTimeout(() => {{
                        if (!window.closed) {{
                            document.body.innerHTML = '<div class="container"><h2>You can now close this tab</h2><p>Return to JupyterLab to continue</p></div>';
                        }}
                    }}, 500);
                }}
            }}, 1000);
        </script>
    </body>
    </html>
"""


class ShopifyAuthenticator:
    """
    Authenticate with Shopify using OAuth2.

    Args:
        shop: Shopify shop name, or its ``*.myshopify.com`` host
        key: Shopify API key
        secret: Shopify API secret
        port: Port to use for the local server
    """

    def __init__(self, shop: str, key: str, secret: str, port: int = 4545) -> None:
        self._shop = shop
        self._key = key or os.getenv("SHOPIFY_API_KEY")
        self._secret = secret or os.getenv("SHOPIFY_API_SECRET")
        self._port = port

    def authenticate(
        self,
        auto_close_delay: int = DEFAULT_AUTO_CLOSE_DELAY,
        timeout: float = DEFAULT_CALLBACK_TIMEOUT,
    ) -> str | None:
        """
        Authenticate with Shopify using OAuth2.

        The local callback server accepts only a request that carries the random
        ``state`` of this call, and stops waiting after ``timeout`` seconds.

        Args:
            auto_close_delay: Delay in seconds to close the browser
            timeout: Seconds to wait for the authorization callback

        Returns:
            Access token

        Raises:
            ValueError: If the key, the secret or the shop is missing, or the shop is
                not a valid shop name or myshopify.com host
        """
        if not self._key or not self._secret or not self._shop:
            raise ValueError("Shopify API key, secret, and shop are required")

        shop_origin = f"https://{normalize_shop(self._shop)}.myshopify.com"

        REDIRECT_URI = f"http://localhost:{self._port}/callback"

        state = secrets.token_urlsafe(32)
        auth_data = {"code": None, "received": False}

        class ShopifyCallbackHandler(BaseHTTPRequestHandler):
            timeout = CALLBACK_REQUEST_TIMEOUT

            def do_GET(handler_self):
                url = urlparse(handler_self.path)
                params = parse_qs(url.query)
                received_state = params.get("state", [""])[0]

                if url.path != "/callback" or not secrets.compare_digest(
                    received_state.encode(), state.encode()
                ):
                    handler_self.send_error(400)
                    return

                auth_data["code"] = params.get("code", [None])[0]
                auth_data["received"] = True

                handler_self.send_response(200)
                handler_self.send_header("Content-type", "text/html")
                handler_self.end_headers()

                handler_self.wfile.write(
                    HTML_AUTH_SUCCESS.format(auto_close_delay=auto_close_delay).encode(
                        "utf-8"
                    )
                )

            def log_message(handler_self, format, *args):
                pass

        auth_params = {
            "client_id": self._key,
            "redirect_uri": REDIRECT_URI,
            "state": state,
        }

        authorization_url = (
            f"{shop_origin}/admin/oauth/authorize?{urlencode(auth_params)}"
        )

        server = HTTPServer(("localhost", self._port), ShopifyCallbackHandler)
        try:
            webbrowser.open(authorization_url)

            deadline = time.monotonic() + timeout
            while not auth_data["received"]:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                server.timeout = remaining
                server.handle_request()
        finally:
            server.server_close()

        auth_code = auth_data["code"]

        # No authorization code received
        if not auth_code:
            logger.error("No authorization code received")
            return None

        # Exchange authorization code for access token
        token_data = {
            "client_id": self._key,
            "client_secret": self._secret,
            "code": auth_code,
        }

        token_response = requests.post(
            f"{shop_origin}/admin/oauth/access_token",
            json=token_data,
            timeout=TOKEN_REQUEST_TIMEOUT,
            allow_redirects=False,
        )

        if token_response.status_code == 200:
            token_info = token_response.json()
            token = token_info["access_token"]
            return token
        else:
            logger.error(f"Token exchange failed: {token_response.text}")
            return None
