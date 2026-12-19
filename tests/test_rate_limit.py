from unittest.mock import patch

import pytest
from shopifyql.client import ShopifyQLClient
from shopifyql.limiter import FixedWindowConfig, FixedWindowRateLimiter


def test_waiting_request_counts_toward_next_window():
    config = FixedWindowConfig(window_seconds=60, max_requests=1)
    with (
        patch("shopifyql.limiter.time.time", return_value=0) as clock,
        patch("shopifyql.client.time.sleep") as sleep,
        patch("shopifyql.client.requests.Session") as session,
    ):

        def next_window(_):
            clock.return_value += 60

        sleep.side_effect = next_window
        session.return_value.post.return_value.json.return_value = {"data": {}}
        with ShopifyQLClient(
            shop="s", access_token="t", rate_limit_config=config
        ) as client:
            for _ in range(3):
                client.graphql_query("q")

        assert sleep.call_count == 2
        assert session.return_value.post.call_count == 3


@pytest.mark.parametrize(
    "config", [FixedWindowConfig(max_requests=0), FixedWindowConfig(window_seconds=0)]
)
def test_rejects_windows_that_cannot_grant_permits(config):
    with pytest.raises(ValueError, match="positive"):
        FixedWindowRateLimiter(config=config)
