from types import SimpleNamespace
from urllib.parse import urlparse

import pytest
import requests
from requests.adapters import HTTPAdapter


@pytest.fixture
def wire(monkeypatch):
    """
    Replace the HTTP transport of `requests`, so a test sees every request that leaves
    the SDK, redirects included, and sends none.

    `responses` maps a host name to `(status code, headers, body)`. Any other host
    answers 200 with `{"data": {"ok": true}}`.
    """
    sent = []
    responses = {}

    def send(self, request, **kwargs):
        sent.append(request)
        status, headers, body = responses.get(
            urlparse(request.url).hostname, (200, {}, '{"data": {"ok": true}}')
        )
        response = requests.Response()
        response.status_code = status
        response.headers.update(headers)
        response._content = body.encode()
        response.url = request.url
        response.request = request
        return response

    monkeypatch.setattr(HTTPAdapter, "send", send)
    return SimpleNamespace(
        sent=sent,
        responses=responses,
        hosts=lambda: [urlparse(request.url).hostname for request in sent],
    )
