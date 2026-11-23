# Changelog

All notable changes to this project will be documented in this file.

The format is based on Keep a Changelog and this project adheres to Semantic Versioning.

## [0.1.4]

- Depends on `requests==2.34.2`, a release, in place of the pre-release `2.34.0.dev1`.

## [0.1.3]

- Security: `ShopifyQLClient` and the OAuth helper validate `shop` (a shop name or a `*.myshopify.com` host) and raise `ValueError` for anything else, so an untrusted `shop` can no longer send the access token, the OAuth `client_secret` or the authorization code to another host.
- Security: the client and the OAuth token exchange do not follow redirects. A redirect from Shopify makes `ShopifyQLClient` raise `ValueError`. The OAuth helper logs the redirect and returns `None`, as it does for any failed token exchange.
- Security: the OAuth helper sends a random `state` and accepts only the callback that returns it, stops waiting after 300 seconds, and closes its local server.
- `query()` and `query_polars()` read each row as the Admin API sends it, a dictionary keyed by column name. 0.1.2 expected a list of values for each row, so its `query()` returned each column's name in place of its value.

## [0.1.2] - 2025-12-09

- Published to PyPI. It has none of the security changes of 0.1.3: upgrade to 0.1.3.

## [0.1.0] - 2025-11-05

- Initial public release.

# Changelog

All notable changes to this project will be documented in this file.

## 0.1.0 - Initial release

- Initial client
