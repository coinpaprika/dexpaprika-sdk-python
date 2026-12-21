# Changelog

All notable changes to the DexPaprika SDK for Python will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- A retry after a `429` never starts before the `Retry-After` the server sent.
  Jitter of ±10% was applied to that figure too, so about half of the retries
  went out early and could meet the same `429` again. It now only adds time.

## [0.14.6] - 2026-12-16

### Changed
- Documentation only: the README and docstrings state the new page limit. Since
  16 December 2026 a free key reads the first 5 pages of a pool or token search,
  and page 6 answers `403` with `plan_required`, `required_tier` `dev`. Dev, Pro
  and Enterprise read every page; without a key you get the first page. The SDK
  raises it as `ApiHTTPError`, with `error_code`, `required_tier` and `param`
  set.
- A cursor now works for one hour and only with the parameters that issued it.
  Keep the filters, the sort and `limit` the same from page to page, or the API
  answers `400` `invalid cursor`.

## [0.14.5] - 2026-12-04

### Changed
- Documentation only: the README says 35 blockchain networks, the count `/networks`
  returns today (it said 36).

## [0.14.4] - 2026-11-23

### Changed
- Documentation only: `tokens.get_multi_prices()` needs an API key. Since
  18 November 2026 the API answers a keyless call with `403` and error
  `plan_required`, which the SDK raises as `ApiHTTPError`. A free key is
  enough and works on the default host. The docstring and the README example
  now say so and build the client with `api_key`. Nothing in the code changes.

## [0.14.3] - 2026-11-16

### Fixed
- `tokens.filter()` sent `fdv_min` and `fdv_max` under those names. The API
  calls them `fdv_usd_min` and `fdv_usd_max`, so today the FDV bounds are
  ignored and the results are not filtered by FDV. They now go out under the
  right names; the argument names do not change. From 23 November 2026 the API
  answers `400` to a query parameter an endpoint does not accept, so before
  this fix any call that set an FDV bound would have failed from that date.

### Changed
- Python 3.10 or newer is required. 3.8 and 3.9 are past end of life and no
  longer receive security fixes, and GitHub's runners no longer provide them.
  pip keeps installing 0.14.2 on those versions. Tests now run on 3.10 to 3.13.

## [0.14.2] - 2026-10-21

### Security
- The per-service response cache is now bounded. It used to be a plain dict:
  every successful GET was kept under an md5 key with a TTL but no cap on how
  many distinct keys could pile up, and an expired entry stayed in memory
  until something happened to read or clear it. An application that forwards
  caller-chosen values (search queries, ids) into the SDK could grow that
  cache without bound for the life of the process. Each service now keeps at
  most `max_cache_entries` (default 256, settable per service) responses,
  evicting the least-recently-used entry first, and sweeps expired entries on
  every insert. `clear_cache(endpoint_prefix)` also now matches against the
  real endpoint instead of the hashed cache key, so passing a prefix clears
  what it says it clears.

## [0.14.1] - 2026-10-21

### Security
- Network ids, pool addresses and token addresses are now checked before they
  go into the request path. A value containing `/`, `\`, `?`, `#`, `%`,
  whitespace or a control character, or one that is empty, `.` or `..`, raises
  `ValueError` and no request is sent. Until now such a value was placed in the
  URL as given, so an application that passed user input to the SDK could be
  made to send its API key to a different endpoint or with a different query,
  for example `pools.get_details("ethereum", "../../../stats")`. Real ids,
  including Sui and Aptos ids with `::` and TON addresses, are sent unchanged.

## [0.14.0] - 2026-10-16

### Added
- Paging past the first page of `/pools/search` and `/tokens/search` (and
  their network and dex scoped variants, including the deprecated
  `pools.list_by_dex()` and `tokens.get_pools()` which proxy search) now needs
  an API key. Without one, a `cursor` request gets a 403 naming the required
  tier; any key, a free one included, removes the limit. `ApiHTTPError` (a
  `requests.exceptions.HTTPError` subclass) exposes the body's `error`,
  `required_tier` and `param` fields as attributes, so an
  `except requests.exceptions.HTTPError:` handler can read which plan is
  needed and which parameter triggered it. An error body without these
  fields leaves all three `None`, so existing handlers keep working
  unchanged.
- Pools gained a `48h` price-change window, matching the `24h`, `6h`, `1h` and
  `5m` windows already supported. `pools.list_by_network()`, `pools.list_by_dex()`
  and `pools.filter()` accept `order_by="price_change_percentage_48h"`;
  `pools.filter()` also takes `price_change_percentage_48h_min` /
  `price_change_percentage_48h_max`. `PoolSearchResult` now carries a
  `price_change_percentage_48h` field. This window is pool-only, same as the
  6h, 1h and 5m ones; token search is unchanged.

### Fixed
- `order_by="price_change_percentage_48h"` on `pools.list_by_network()` was
  silently mapped to `volume_usd_24h` because the field was missing from the
  pool sort allowlist, so a 48h sort request actually sorted by 24h volume.
- A key sent to `api-pro.dexpaprika.com` without the `api_` prefix it was
  issued with got a Cloudflare 403 page: an HTML body, not JSON. The client
  reported this as a bare "403 Forbidden" with no indication of what went
  wrong. It now raises a dedicated error, `KeyRefusedError`, saying plainly
  that the API key was refused before it reached the API, with a pointer to
  check what landed in the request and where to find keys. A 403 whose body
  is JSON, such as `plan_required`, is unaffected and keeps its existing
  handling.

## [0.13.0] - 2026-10-14

### Added
- `pools.get_indicator()` and `tokens.get_indicator()` for
  `GET /networks/{network}/pools/{pool_address}/indicators` and
  `GET /networks/{network}/tokens/{token_address}/indicators`: rsi, ema, macd,
  bbands and vwap. Only the parameters you pass are sent, so an indicator you
  do not ask for never gets the server's defaults. `period` applies to rsi,
  ema, bbands and vwap; `fast_period`, `slow_period` and `signal_period` apply
  to macd only; `std_dev` applies to bbands only. A parameter that belongs to
  a different indicator raises `requests.HTTPError` with status 400 naming
  the parameter. Returns the new `IndicatorResponse` model: `parameters` (what
  the API actually used), `data` (oldest first, cursor-paginated through
  `has_next_page` / `next_cursor`), each point an `IndicatorDataPoint` with
  `timestamp` plus whichever of `value`, `macd`, `signal`, `histogram`,
  `upper`, `middle`, `lower` that indicator computes.
- All five pool indicators are available on every plan, keyless included,
  with the same interval and history limits as `pools.get_ohlcv()` for your
  plan. Token indicators require a Dev, Pro or Enterprise plan, called on
  `api-pro.dexpaprika.com`; a keyless or free-key call gets HTTP 403 naming
  the required plan. See [rate limits](https://docs.dexpaprika.com/knowledge-base/rate-limits),
  [current plans](https://dexpaprika.com/api/pricing), the
  [pool reference](https://docs.dexpaprika.com/api-reference/pools/get-a-technical-indicator-for-a-pool),
  the [token reference](https://docs.dexpaprika.com/api-reference/tokens/get-a-technical-indicator-for-a-token)
  and the [tutorial](https://docs.dexpaprika.com/tutorials/technical-indicators).

## [0.12.2] - 2026-09-29

### Changed
- The README and docstrings now just say to send the key on its own as the whole Authorization value.

## [0.12.1] - 2026-09-29

### Fixed
- `OHLCVRecord` no longer fails validation on a candle without `volume`. The API leaves the field out when a candle's USD volume rounds down to 0, which happens on quiet minutes even for large tokens: `tokens.get_ohlcv()` on UNI at `1m` raised `ValidationError` on production. `volume` now defaults to 0. Applies to `pools.get_ohlcv()` too, which shares the model.

## [0.12.0] - 2026-09-29

### Added
- `tokens.get_ohlcv()` for `GET /networks/{network}/tokens/{token_address}/ohlcv`: USD candles for a token, volume-weighted across every pool it trades in on that network. Same parameters as `pools.get_ohlcv()` (`start`, `end`, `limit` up to 1000, `interval`) except there is no `inversed`, since there is no second token to invert against. Returns the same `OHLCVRecord` model as pool OHLCV.
- This endpoint requires a Dev, Pro or Enterprise plan; call it on `api-pro.dexpaprika.com` by passing `base_url` and your key to the client. A keyless or free-key call gets `403` with the plan requirement in the message. Dev-plan history is limited to the last 30 days. See [current plans and limits](https://dexpaprika.com/api/pricing) and the [endpoint reference](https://docs.dexpaprika.com/api-reference/tokens/get-ohlcv-data-for-a-token).

### Fixed
- The response cache kept almost everything for 24 hours. The TTL was picked by substring, and every data path starts with `/networks/`, so token details, prices, pool search, transactions and OHLCV were all cached like the network list. OHLCV, transactions and multi-token prices now cache for 1 minute, pools for 5, tokens for 10; only the network and DEX lists keep 24 hours. `skip_cache=True` and `clear_cache()` still work as before.

## [0.11.1] - 2026-09-28

Two models were silently dropping fields the API sends.

### Fixed
- `Transaction` (rows of `pools.get_transactions()`) now keeps `created_at`, `token_0_symbol`, `token_1_symbol`, `volume_0`, `volume_1`, `price_0`, `price_1`, `price_0_usd`, `price_1_usd`, `chain`, `factory_id`, `created_at_block_hash` and `canonical_chain`. Before this release only the block number told you when a trade happened, and there was no USD value on the row. `volume_0`/`volume_1` are the amounts in whole token units without a sign; `amount_0`/`amount_1` stay the raw signed integers.
- `TokenPrice` (items of `tokens.get_multi_prices()`) now keeps `last_updated`.

All new fields are optional, so code that read the old fields is unaffected.

## [0.11.0] - 2026-09-28

Time filters on transactions and search take relative times.

### Added
- `pools.get_transactions()` takes `from_timestamp` and `to_timestamp` as a string as well as an int: a relative offset from now such as `"-1h"` or `"-24h"`, RFC3339 or `YYYY-MM-DD`, next to Unix seconds. `from_timestamp="-1h"` returns the last hour of trades. The API accepts these shapes since 2026-09-28.
- `created_after` and `created_before` on `pools.filter()` and `tokens.filter()` already took a string; their docstrings now list the same shapes, so `created_after="-24h"` returns what was created in the last day.

Unix seconds keep working unchanged.

## [0.10.0] - 2026-09-25

OHLCV availability now depends on your plan. This release documents the change, makes the SDK accept the full `limit` the API allows, and makes a refused request say why.

### API changes this release documents
- **OHLCV history depth and candle interval are per plan since 2026-09-25.** Without a key: the last 24 hours at `1h`, `6h`, `12h` and `24h`. Free key: 7 days at `10m` and longer (`1m` and `5m` are paid). Dev: 30 days at every interval. Pro and Enterprise: unlimited. A `start` or `end` outside the window, or a finer interval than the plan allows, is answered with `403`. See [OHLCV limits by plan](https://docs.dexpaprika.com/knowledge-base/rate-limits#ohlcv-limits-by-plan).
- **`start` and `end` accept a relative offset from now:** `-24h`, `-7d`, `-90m`, `-30s`. `start="-24h"` selects the last 24 hours, which every plan may query. `start` is a string, so this works in 0.9.0 too.
- A missing or malformed `start` or `end` is answered with `400`.

### Changed
- **HTTP errors carry the API's message.** A `403` on OHLCV used to raise `403 Client Error: Forbidden for url: ...`, which does not say what to change. When the error body has a `message`, the `HTTPError` text is now that message, for example `403 Client Error: OHLCV history beyond the last 24 hours requires an API key (free key: 7 days, Dev plan: 30 days, Pro plan: unlimited) for url: ...`. It is still a `requests.HTTPError` with `.response` attached, so existing `except` clauses keep working, and 4xx is still not retried.
- `get_ohlcv` docstring describes the relative offset and the per-plan window.

### Fixed
- **`get_ohlcv` rejected `limit` above 366.** The API accepts up to 1000 candles per request; the SDK now does too.
- The `end` docstring claimed a 1-year cap after `start`. The API has none: one paid-key request returned 692 daily candles spanning November 2024 to September 2026.
- The README example, `examples/advanced_example.py` and the live OHLCV test asked for a week (or since yesterday's midnight), which returns 403 without a key. They use `start="-24h"`.

## [0.9.0] - 2026-08-14

### Added
- **Optional API key.** `DexPaprikaClient(api_key=...)`, falling back to the `DEXPAPRIKA_API_KEY` environment variable when no argument is given. Keyless remains the default and is unchanged: without a key the client sends exactly what it sent before. The key is transmitted as the **entire** `Authorization` value, with no `Bearer` prefix and no other scheme word, because the API checksums the raw header and a scheme word returns 401.
- The host is never inferred from the presence of a key. Free keys are served from the default `base_url` and only Pro moves to `api-pro.dexpaprika.com`, which callers set through `base_url`. Sending a free key to the Pro host returns 403, so guessing would break exactly the people who just registered.

### Fixed
- **The User-Agent was pinned to `DexPaprika-SDK-Python/0.5.1`** while the package shipped 0.8.0, so every request misreported which version of the SDK sent it. It is now derived from `__version__`. A caller-supplied `user_agent` still wins.

### Notes
- 21 new tests covering the bare-key format against five scheme words, keyless behaviour, argument-beats-environment precedence, whitespace handling, rejection of keys carrying header-injection characters, and the host rules.
- A key the API cannot read is ignored rather than rejected on the data endpoints: the call returns `200` with real data while quietly serving the keyless tier. `/usage` is the only endpoint that reports the truth, and its `plan` field is the way to confirm a key is landing.

## [0.8.0] - 2026-08-14

### Breaking Changes
- **API endpoint removed (410 Gone)**: `GET /networks/{network}/dexes/{dex}/pools`
  was removed by DexPaprika. `pools.list_by_dex()` now calls
  `/networks/{network}/pools/search` with the `dex_name` filter. The `dex_id`
  argument is unchanged and is sent as `dex_name`. Despite the parameter name,
  that filter matches the DEX id (`curve`, `uniswap_v3`) case-insensitively. A
  display name such as `Uniswap V3` returns an empty result set instead of an
  error, so pass the `dex_id` field from `GET /networks/{network}/dexes`.
- **Response shape changed**: `pools.list_by_dex()` now returns the
  cursor-paginated `PoolSearchResponse` (rows under `results` plus
  `has_next_page` / `next_cursor`; `.pools` remains a backward-compatible alias
  for `.results`). There is no `page_info`. `page` is accepted but ignored;
  pass `cursor=...` to page.
- **Field renames on pool rows**: the 24h volume is `volume_usd_24h`, not
  `volume_usd`, and the transaction count is `transactions_24h`, not
  `transactions`.
- `order_by` is no longer validated against `VALID_ORDER_BY_VALUES` on
  `list_by_dex`. Legacy values such as `volume_usd` are mapped to the canonical
  search fields, so canonical names like `liquidity_usd` now work too.

### Fixed
- `PoolSearchToken` matches the wire: tokens inside a search result carry `id`,
  `chain` and `has_image`. `name` and `symbol` are kept as optional fields and
  come back as None.
- Added the missing `price_change_percentage_6h` field to `PoolSearchResult`.
- The `advanced_example.py` DEX section printed `None/None` pairs and a missing
  `volume_usd`. It now labels pools by token id when no symbol is returned.
- The `Dex` model declared the identifier as `id`, but
  `GET /networks/{network}/dexes` returns it as `dex_id`. Every `Dex.id` was
  therefore `None` and the real value was dropped. The field is now `dex_id`,
  and `Dex.id` stays as a read-only alias that returns it. The model also picked
  up `volume_usd_24h`, `txns_24h` and `pools_count`, which the wire has always
  sent and the model silently discarded.
- `advanced_example.py` read `dexes.dexes[0].id`, which was `None`, so
  `list_by_dex()` raised "dex_id is required" before it could make a request.
  It now reads `dex_id`.

## [0.7.0] - 2026-08-07

### Added
- **Short price-change windows on pools**: `/networks/{network}/pools/search`
  now accepts `price_change_percentage_6h`, `price_change_percentage_1h` and
  `price_change_percentage_5m` as `order_by` values. All three were added to
  `POOL_SORT_CANONICAL`, so `pools.list_by_network()` and `pools.filter()` pass
  them through instead of silently falling back to `volume_usd_24h`.
- **Price-change bounds on `pools.filter()`**: eight new keyword arguments,
  `price_change_percentage_{24h,6h,1h,5m}_{min,max}`. The 24h pair was missing
  as well, so all four windows are now filterable. Values are percentages and
  negatives are meaningful: `price_change_percentage_24h_max=-20` selects pools
  down at least 20% on the day.
- **24h price-change bounds on `tokens.filter()`**: two new keyword arguments,
  `price_change_percentage_24h_min` and `_max`.
  `/networks/{network}/tokens/search` applies both, so the SDK now exposes them.
- **`PoolSearchResult.price_change_percentage_6h`**: the search endpoint returns
  this field and the model was dropping it.

### Notes
- The 6h, 1h and 5m windows are pool-only; 24h is not. `/tokens/search` returns
  HTTP 400 when asked to sort by a short window, and token rows carry no 5m
  field, so `TOKEN_SORT_CANONICAL` is deliberately left without those three
  while keeping `price_change_percentage_24h`. A short window passed to a token
  method as a sort field falls back to `volume_usd_24h`. Regression tests pin
  the split on both the sort side and the filter side.
- `/tokens/search` answers 200 to a 6h, 1h or 5m filter bound and then ignores
  it, so `tokens.filter()` does not accept those three. Passing one raises
  `TypeError` rather than returning an unfiltered page that looks filtered.
- An unknown filter param is ignored by the API, which still answers 200 with a
  full unfiltered result set, so a typo in a bound would look like a working
  call returning the wrong pools. The new tests assert against the API's own
  `query` echo, which lists only the parameters it recognised.

## [0.6.0] - 2026-07-15

### Breaking Changes
- **API endpoint removed (410 Gone)**: `GET /networks/{network}/tokens/{address}/pools`
  was removed by DexPaprika. `tokens.get_pools()` now calls the unified
  `/networks/{network}/pools/search` endpoint with its new `token_address`
  parameter. The method signature is unchanged.
- **Response shape changed**: `tokens.get_pools()` now returns the
  cursor-paginated `PoolSearchResponse` (rows under `results` plus
  `has_next_page` / `next_cursor`; `.pools` remains a backward-compatible alias
  for `.results`). `page` is accepted but ignored; pass `cursor=...` to page.
- **Network-scoped only**: the cross-network `/pools/search` endpoint accepts
  `token_address` but silently ignores it, so `get_pools()` still requires a
  network.
- **Deprecated parameters**: `address` (pair queries) and `reorder`
  (pair-perspective flip) have no `/pools/search` equivalent. They now emit a
  `DeprecationWarning` and are not sent; repeating `token_address` on the API
  side is last-wins, not a pair filter. Filter the returned pools client-side
  to match a pair.
- Legacy `order_by` values (such as `volume_usd`) are mapped to the canonical
  search names automatically; an unknown token address returns an empty result
  set, not an error.

## [0.5.1] - 2026-07-01

### Added
- **`DeprecatedEndpointError`**: when the API returns an error whose body carries a `replacement` field, the client now raises this typed exception (subclass of `DexPaprikaError`) with the API message + `Use <replacement> instead.`, and `.replacement` / `.api_message` / `.status_code` accessors, instead of a bare `requests.HTTPError`. Not retried. Generic across any error status carrying a `replacement`.

## [0.5.0] - 2026-06-30

### Breaking Changes
- **API endpoints removed (410 Gone)**: `/networks/{network}/pools`,
  `/networks/{network}/pools/filter`, `/networks/{network}/tokens/top` and
  `/networks/{network}/tokens/filter` were removed by DexPaprika. The SDK now
  uses the unified `/networks/{network}/pools/search` and
  `/networks/{network}/tokens/search` endpoints.
- **Response shape changed**: `pools.list_by_network()`, `pools.list()`,
  `pools.filter()`, `tokens.get_top()` and `tokens.filter()` now return
  cursor-paginated responses with rows under `results` plus `has_next_page` and
  `next_cursor` (no more `page_info`). `.pools` / `.tokens` remain as
  backward-compatible aliases for `.results`.
- **Item fields changed**: pool items use `id` (pool address), `volume_usd_24h`,
  `volume_usd_7d`, `volume_usd_30d`, `liquidity_usd`, `transactions_24h`,
  `price_usd`, `price_change_percentage_5m/1h/24h`. Token items are flat and use
  `address`, `price_usd`, `volume_usd_24h/7d/30d`, `liquidity_usd`, `fdv_usd`,
  `txns_24h`, `price_change_percentage_24h` (no `name`/`symbol`, no nested time
  metrics).
- Removed `TopTokenTimeMetrics` (no analog in the flat search shape).

### Changed
- Method signatures are unchanged for backward compatibility. Legacy `order_by` /
  `sort_by` values (e.g. `volume_usd`, `volume_24h`, `transactions`, `fdv`) and
  legacy filter param names (e.g. `volume_24h_min`) are mapped to the canonical
  search names automatically; unknown sort fields fall back to `volume_usd_24h`.
- `page` is still accepted but ignored (the search endpoints are cursor-based); a
  new optional `cursor` parameter was added to the migrated methods.
- `order_by` is no longer validated against a fixed enum (unknown values map to a
  default instead of raising).
- New Pydantic models: `PoolSearchToken`, `PoolSearchResult`, `PoolSearchResponse`,
  `TokenSearchResult`, `TokenSearchResponse`. `FilteredPool`, `PoolFilterResponse`,
  `TopToken`, `TopTokensResponse`, `FilteredToken` and `TokenFilterResponse` are
  retained as aliases of the new models.
- Updated SDK version to 0.5.0 and the user agent string.

### Unchanged
- DEX pools (`dexes`/`pools.list_by_dex`), pool detail, OHLCV, transactions, token
  pools, token detail, multi/prices, search, networks, dexes and stats endpoints
  are untouched.

## [0.4.0] - 2026-03-31

> **Never published to PyPI.** The publish job for this tag failed: `publish.yml` still
> authenticated with a username and password, which PyPI had already retired, so it returned
> `403 Username/Password authentication is no longer supported`. Nobody uploaded it by hand
> afterwards, and the gap went unnoticed until 2026-08-18 because the log rendered the failure
> as a bare `403 Forbidden` (twine prints Python's canonical status phrase and discards the
> explanation PyPI sends).
>
> `pip install dexpaprika-sdk==0.4.0` therefore fails, and installable history skips from
> 0.3.0 to 0.5.1. The changes below are real and shipped, in 0.5.1 and later. The tag
> `v0.4.0` still points at the code. The GitHub release was removed so it stops advertising
> a version that cannot be installed.
>
> Fixed for good in 0.9.0: the workflow now uses an API token and triggers on the tag push
> rather than on release creation, which a bot-authored release never fired.

### Added
- **Pool filtering**: `pools.filter()` method for advanced pool filtering by volume, liquidity, transactions, and creation date on any network
- **Top tokens**: `tokens.get_top()` method for discovering top tokens on a network ranked by volume, price, liquidity, or other metrics
- **Token filtering**: `tokens.filter()` method for filtering tokens by volume, liquidity, FDV, transactions, and creation date
- **Batch prices**: `tokens.get_multi_prices()` method for getting prices of up to 10 tokens in a single request
- New Pydantic models: `PoolFilterResponse`, `TopToken`, `TopTokenTimeMetrics`, `TopTokensResponse`, `FilteredToken`, `TokenFilterResponse`, `TokenPrice`
- Optional `volume_usd_7d`, `liquidity_usd` fields on `Pool` model
- Optional `type`, `status`, `has_image` fields on `Token` model
- Tests for all new endpoints

### Changed
- Updated SDK version to 0.4.0
- Updated user agent string
- Migrated Pydantic models from deprecated `class Config` to `ConfigDict`
- Updated README with new endpoint examples and documentation

## [0.3.0] - 2025-01-27

### Breaking Changes
- **DEPRECATED**: Global pools method `pools.list()` due to DexPaprika API v1.3.0 changes
- **MIGRATION REQUIRED**: The global `/pools` endpoint now returns `410 Gone`
- All pool operations now require network specification for better performance

### Added
- Automatic fallback for deprecated `pools.list()` method to Ethereum network
- New `reorder` parameter in `tokens.get_pools()` method for reordering pool metrics
- Comprehensive deprecation warnings with migration guidance
- Enhanced error handling for `410 Gone` responses

### Changed
- Updated SDK version to 0.3.0 to reflect API compatibility with DexPaprika v1.3.0
- Improved documentation with migration examples
- Updated user agent string to match new SDK version

### Migration Guide
```python
# Before (deprecated):
pools = client.pools.list()

# After (recommended):
pools = client.pools.list_by_network('ethereum')
pools = client.pools.list_by_network('solana')
pools = client.pools.list_by_network('fantom')

# Token pools with reordering (new feature):
pools = client.tokens.get_pools(
    network_id="ethereum",
    token_address="0x...",
    reorder=True  # Makes the specified token primary for all metrics
)
```

## [0.2.0] - 2024-07-01

### Added
- Retry with exponential backoff mechanism for API requests
  - Automatic retry for connection errors, timeouts, and server errors (5xx)
  - Configurable retry count and backoff times
  - Default backoff times: 100ms, 500ms, 1s, and 5s with random jitter
- TTL-based caching system
  - Intelligent caching with different TTLs for different types of data
  - Support for caching parameterized requests
  - Skip cache option to force fresh data
  - Cache clearing functionality
- Example code demonstrating new features
- Unit tests for caching and retry functionality

### Changed
- Updated documentation to reflect new features
- Improved error handling for API requests

## [0.1.0] - 2024-06-01

### Added
- Initial release of the DexPaprika SDK
- Support for all DexPaprika API endpoints
- Type-safe response models using Pydantic
- Parameter validation
- API services: Networks, Pools, Tokens, DEXes, Search, Utils
- Basic examples
- Unit tests 