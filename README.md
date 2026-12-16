# DexPaprika Python SDK

[![PyPI version](https://badge.fury.io/py/dexpaprika-sdk.svg)](https://badge.fury.io/py/dexpaprika-sdk)
[![Python Version](https://img.shields.io/pypi/pyversions/dexpaprika-sdk)](https://pypi.org/project/dexpaprika-sdk/)
[![Tests](https://github.com/coinpaprika/dexpaprika-sdk-python/actions/workflows/tests.yml/badge.svg)](https://github.com/coinpaprika/dexpaprika-sdk-python/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A Python client for the DexPaprika API. This SDK provides easy access to real-time data from decentralized exchanges across multiple blockchain networks.

## Features

- Access data from 35 blockchain networks
- Query information about DEXes, liquidity pools, and tokens
- Get detailed price information, trading volume, and transactions
- **Filter pools and tokens** by volume, liquidity, FDV, transactions, and creation date
- **Get top tokens** on any network ranked by volume or other metrics
- **Batch price lookups** for up to 10 tokens in a single request
- Search across the entire DexPaprika ecosystem
- Automatic parameter validation with clear error messages
- Type-safe response objects using Pydantic models
- Built-in retry with exponential backoff for API failures
- Intelligent caching system with TTL-based expiration

## Installation

```bash
# Install via pip
pip install dexpaprika-sdk

# Or install from source
git clone https://github.com/coinpaprika/dexpaprika-sdk-python.git
cd dexpaprika-sdk-python
pip install -e .
```

## Using an API key (optional)

**The SDK works without a key.** No signup, no card. Everything
below is optional.

A free key raises the monthly credit allowance. It does **not** raise the
per-minute request limit, which is the same on both free tiers. Current figures
are on the [rate limits page](https://docs.dexpaprika.com/knowledge-base/rate-limits).

```python
from dexpaprika_sdk import DexPaprikaClient

# Explicit
client = DexPaprikaClient(api_key="api_your_key_here")

# Or leave it out and set DEXPAPRIKA_API_KEY in the environment
client = DexPaprikaClient()
```

An explicit argument wins over the environment variable, and no key at all keeps
the previous keyless behaviour unchanged.

**Send the key on its own.** The key is the entire `Authorization` value, with
nothing in front of it. You never write the header yourself, so this only
matters if you are debugging what went out.

**Dev and Pro customers** also set the base URL, because the host does not change on its
own. Free keys are served from the default host and sending one to the Pro host
returns 403, so the switch has to be deliberate:

```python
client = DexPaprikaClient(
    api_key="api_your_pro_key",
    base_url="https://api-pro.dexpaprika.com",
)
```

**One gotcha worth knowing.** On the data endpoints a key the API cannot read is
ignored rather than rejected: the call returns `200` with real data and you are
quietly served as an anonymous caller. If you want to confirm a key is landing,
call `/usage` and check the `plan` field; `keyless` means the key never arrived.

## Migration Guide (v0.7.0)

**Important:** DexPaprika removed `GET /networks/{network}/dexes/{dex}/pools`
(it now returns `410 Gone`). `pools.list_by_dex()` was repointed to
`/networks/{network}/pools/search` with a `dex_name` filter:

- The method signature is unchanged apart from a new optional `cursor`. The
  `dex_id` argument is now sent as the `dex_name` query parameter. Despite that
  parameter's name it matches the DEX **id** from `GET /networks/{network}/dexes`
  (the `dex_id` field), case-insensitively. Passing that response's `dex_name`
  field instead, a human display name such as `Uniswap V3`, returns HTTP 200 with
  an empty result set rather than an error, so always pass the id.
- The response is the cursor-paginated search shape (rows under `results`,
  `.pools` remains a backward-compatible alias). `page` is accepted but ignored;
  pass `cursor=...` to page.
- Pool items no longer carry a bare `volume_usd`. The 24h figure is
  `volume_usd_24h`, alongside `volume_usd_7d` and `volume_usd_30d`. There is no
  `page_info` on the response.
- `order_by="volume_usd"` keeps working and is mapped to `volume_usd_24h`. The
  strict `order_by` enum check was dropped so canonical search fields such as
  `liquidity_usd` are accepted too.
- Tokens inside a search result carry `id`, `chain` and `has_image` only. Call
  `client.tokens.get_details(chain, id)` if you need names or symbols.

```python
# Before:
pools = client.pools.list_by_dex("ethereum", "uniswap_v3", limit=5)
for p in pools.pools:
    print(p.volume_usd)

# After: paging past the first page needs an API key (a free key reads
# 5 pages per search), so the client used here is constructed from
# DEXPAPRIKA_API_KEY rather than left keyless.
client = DexPaprikaClient()
pools = client.pools.list_by_dex("ethereum", "uniswap_v3", limit=5)
for p in pools.results:          # .pools still works as an alias
    print(p.id, p.volume_usd_24h)
if pools.has_next_page:
    more = client.pools.list_by_dex(
        "ethereum", "uniswap_v3", limit=5, cursor=pools.next_cursor,
    )
```

## Migration Guide (v0.6.0)

**Important:** DexPaprika removed `GET /networks/{network}/tokens/{address}/pools`
(it now returns `410 Gone`). `tokens.get_pools()` was repointed to
`/networks/{network}/pools/search` with its new `token_address` parameter:

- The method signature is unchanged; the response is now the cursor-paginated
  search shape (rows under `results`, `.pools` remains a backward-compatible
  alias). `page` is accepted but ignored; pass `cursor=...` to page.
- The token filter is network-scoped only. The cross-network `/pools/search`
  endpoint accepts `token_address` but silently ignores it, so `get_pools()`
  still requires a network.
- The `address` (pair queries) and `reorder` (pair-perspective flip) parameters
  have no `/pools/search` equivalent. They are deprecated, warn, and are not
  sent. Repeating `token_address` on the API side is last-wins, not a pair
  filter, so filter the returned pools client-side to match a pair.
- An unknown token address returns an empty result set, not an error.

```python
# Paging past the first page needs an API key (a free key reads 5 pages
# per search), so the client used here is constructed from DEXPAPRIKA_API_KEY
# rather than left keyless.
client = DexPaprikaClient()
pools = client.tokens.get_pools("ethereum", "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2", limit=5)
for p in pools.results:
    print(p.id, p.volume_usd_24h)
if pools.has_next_page:
    more = client.tokens.get_pools(
        "ethereum", "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2",
        limit=5, cursor=pools.next_cursor,
    )
```

## Migration Guide (v0.5.0)

**Important:** DexPaprika removed four REST endpoints (they now return `410 Gone`)
and replaced them with unified search endpoints. The SDK was repointed
accordingly:

- `pools.list_by_network()` and `pools.filter()` now call `/networks/{network}/pools/search`
- `tokens.get_top()` and `tokens.filter()` now call `/networks/{network}/tokens/search`

Method signatures are unchanged (your existing `order_by` / `sort_by` / `sort_dir`
values keep working; legacy sort fields and filter names are mapped to the new
canonical ones automatically). What changed is the response shape:

- Responses now expose rows under `results` (with `has_next_page` and `next_cursor`)
  instead of `pools` / `tokens` / `page_info`. The old `.pools` / `.tokens`
  attributes remain as backward-compatible aliases for `.results`.
- Pagination is cursor-based. `page` is still accepted for backward compatibility
  but is ignored; pass `cursor=...` to page through results.
- Pool items: `id` is the pool address, volume is split into
  `volume_usd_24h` / `volume_usd_7d` / `volume_usd_30d`, transactions are
  `transactions_24h`, and price moves are `price_change_percentage_5m/1h/6h/24h/48h`.
- Token items are flat and identified by `address` (no `name`/`symbol`, no nested
  time-interval objects): `price_usd`, `volume_usd_24h/7d/30d`, `liquidity_usd`,
  `fdv_usd`, `txns_24h`, `price_change_percentage_24h`.

```python
# Before:
pools = client.pools.list_by_network("ethereum")
for p in pools.pools:
    print(p.volume_usd)

# After:
pools = client.pools.list_by_network("ethereum")
for p in pools.results:          # .pools still works as an alias
    print(p.volume_usd_24h)
```

## Migration Guide (v0.3.0)

**Important:** Version 0.3.0 includes breaking changes due to DexPaprika API v1.3.0 updates.

### Global Pools Endpoint Deprecation

The global `/pools` endpoint has been removed. If you were using `client.pools.list()`, you need to update your code:

**Before (deprecated):**
```python
# This method is deprecated and will show warnings
pools = client.pools.list(limit=10)
```

**After (recommended):**
```python
# Use network-specific methods instead
eth_pools = client.pools.list_by_network("ethereum", limit=10)
solana_pools = client.pools.list_by_network("solana", limit=10)
```

### Backward Compatibility

For backward compatibility, the deprecated `pools.list()` method will:
- Show deprecation warnings
- Automatically fall back to Ethereum network
- Continue working until a future version

We strongly recommend updating your code to use network-specific methods for better performance and future compatibility.

## Usage

### Basic Example

```python
from dexpaprika_sdk import DexPaprikaClient

# Create a new client
client = DexPaprikaClient()

# Get a list of supported networks
networks = client.networks.list()
for network in networks:
    print(f"- {network.display_name} ({network.id})")

# Get stats about the DexPaprika ecosystem
stats = client.utils.get_stats()
print(f"DexPaprika stats: {stats.chains} chains, {stats.pools} pools")

# Get top pools by volume (network-specific)
pools = client.pools.list_by_network(
    network_id="ethereum",
    limit=5,
    order_by="volume_usd_24h",
    sort="desc"
)
for pool in pools.results:
    token_pair = f"{pool.tokens[0].symbol}/{pool.tokens[1].symbol}" if len(pool.tokens) >= 2 else "Unknown Pair"
    print(f"- {token_pair} on {pool.dex_name} ({pool.chain}): ${pool.volume_usd_24h or 0:,.2f} volume")
```

### Advanced Examples

#### Get pools for a specific network

```python
# Get top Ethereum pools
eth_pools = client.pools.list_by_network(
    network_id="ethereum",
    limit=5,
    order_by="volume_usd_24h",
    sort="desc"
)
# Rows are under `results`; pagination is cursor-based (has_next_page / next_cursor)
```

#### Get pools for a specific DEX

```python
# Get top Uniswap V3 pools on Ethereum.
# Backed by /networks/{network}/pools/search with a dex_name filter; the
# dedicated /dexes/{dex}/pools endpoint was removed and returns 410 Gone.
uniswap_pools = client.pools.list_by_dex(
    network_id="ethereum",
    dex_id="uniswap_v3",
    limit=5,
    order_by="volume_usd_24h",
    sort="desc"
)
for pool in uniswap_pools.results:
    print(pool.id, pool.dex_id, pool.volume_usd_24h)

# Rows are under `results`; pagination is cursor-based (has_next_page / next_cursor)
if uniswap_pools.has_next_page:
    next_page = client.pools.list_by_dex(
        network_id="ethereum",
        dex_id="uniswap_v3",
        limit=5,
        cursor=uniswap_pools.next_cursor,
    )
```

#### Get details for a specific pool

```python
# Get details for a specific pool
pool_details = client.pools.get_details(
    network_id="ethereum", 
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640"  # USDC/WETH Uniswap v3 pool
)
```

#### Get OHLCV data for a pool

```python
# Hourly candles for the last 24 hours, which works without a key
ohlcv_data = client.pools.get_ohlcv(
    network_id="ethereum",
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    start="-24h",
    interval="1h",
    limit=24
)
```

`start` and `end` take a relative offset from now (`-24h`, `-7d`, `-90m`) as well as ISO dates and Unix timestamps. How far back you can go and how fine the candles can be depends on your plan: without a key, the last 24 hours at `1h` and longer; a free key opens 7 days at `10m` and longer; Dev 30 days at every interval; Pro unlimited. A request outside your plan raises `requests.HTTPError` with status 403 and the API's message. Full table: [OHLCV limits by plan](https://docs.dexpaprika.com/knowledge-base/rate-limits#ohlcv-limits-by-plan).

#### Filter pools by metrics

```python
# Find high-volume Ethereum pools
filtered = client.pools.filter(
    network_id="ethereum",
    volume_24h_min=100000,
    txns_24h_min=50,
    sort_by="volume_24h",
    sort_dir="desc",
    limit=10
)
for pool in filtered.results:
    token_pair = f"{pool.tokens[0].symbol}/{pool.tokens[1].symbol}" if len(pool.tokens) >= 2 else "Unknown"
    print(f"- {token_pair}: ${pool.volume_usd_24h or 0:,.0f} volume")
```

#### Sort and filter by price move

Pools can be sorted and filtered on five price-change windows: `48h`, `24h`,
`6h`, `1h` and `5m`. Pass the window to `sort_by` / `order_by`, or bound it with
the matching `_min` / `_max` filter. Tokens support the 24h window only; the
table further down has the exact split.

```python
# Biggest 5-minute movers on Ethereum
movers = client.pools.list_by_network(
    network_id="ethereum",
    order_by="price_change_percentage_5m",
    sort="desc",
    limit=10
)
for pool in movers.results:
    print(f"- {pool.id}: {pool.price_change_percentage_5m or 0:+.2f}% in 5m")

# Pools down at least 20% on the day, with real liquidity behind them.
# Bounds are percentages, so a drop is a negative *_max.
dumping = client.pools.filter(
    network_id="ethereum",
    price_change_percentage_24h_max=-20,
    liquidity_usd_min=50000,
    limit=10
)
for pool in dumping.results:
    print(f"- {pool.id}: {pool.price_change_percentage_24h or 0:.2f}% 24h")

# Combine bounds to find a short spike that has not yet shown up in the day
spiking = client.pools.filter(
    network_id="ethereum",
    price_change_percentage_1h_min=50,
    price_change_percentage_24h_max=10,
    limit=10
)
```

Available bounds on `pools.filter()`: `price_change_percentage_48h_min` /
`_max`, `price_change_percentage_24h_min` / `_max`,
`price_change_percentage_6h_min` / `_max`, `price_change_percentage_1h_min` /
`_max`, `price_change_percentage_5m_min` / `_max`.

The token side is narrower, and the line falls in a different place for sorting
than for filtering:

| | pools | tokens |
|---|---|---|
| sort by `price_change_percentage_24h` | yes | yes |
| sort by `_48h`, `_6h`, `_1h`, `_5m` | yes | no, HTTP 400 |
| filter on `price_change_percentage_24h_min` / `_max` | yes | yes |
| filter on `_48h`, `_6h`, `_1h`, `_5m` bounds | yes | 200, then ignored |

So `tokens.get_top()` and `tokens.filter()` take the 24h window only, while
pools support `48h`, `24h`, `6h`, `1h` and `5m`. `/networks/{network}/tokens/search`
rejects the 48h, 6h, 1h and 5m sort fields with HTTP 400, and token rows carry
no 5m field at all. One of those windows handed to a token method as `order_by`
falls back to `volume_usd_24h` rather than failing.

Those four bounds are a nastier case on the filter side. `/tokens/search` answers
200 to `price_change_percentage_6h_min` and then ignores it, returning a full
unfiltered page that looks filtered, so `tokens.filter()` does not accept any
of the four at all. Passing one raises `TypeError` in your process instead of
handing you wrong rows.

```python
# Tokens up at least 20% on the day, ordered by volume
movers = client.tokens.filter(
    network_id="ethereum",
    price_change_percentage_24h_min=20,
    limit=10
)
for token in movers.results:
    print(f"- {token.address}: {token.price_change_percentage_24h or 0:+.2f}% 24h")
```

#### Get OHLCV data for a token

```python
# Hourly USD candles for a token over the last 24 hours
ohlcv_data = client.tokens.get_ohlcv(
    network_id="ethereum",
    token_address="0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2",  # WETH
    start="-24h",
    interval="1h",
    limit=24
)
```

Each candle is a volume-weighted USD price across every pool the token trades
in on that network; volume is USD traded across all of them. Same record shape
as pool OHLCV, and `start` / `end` take the same formats (a relative offset
such as `-24h` or `-7d`, RFC3339, `yyyy-mm-dd`, or a Unix timestamp). Unlike
pool OHLCV there is no `inversed` parameter, since there is no second token to
invert against.

This endpoint requires a Dev, Pro or Enterprise plan; call it on
`api-pro.dexpaprika.com`. A keyless or free-key call gets HTTP 403 with the
plan requirement in the message. Point the client at the Pro host:

```python
client = DexPaprikaClient(
    api_key="api_your_dev_or_pro_key",
    base_url="https://api-pro.dexpaprika.com",
)
```

Dev-plan history is limited to the last 30 days. See [current plans and limits](https://dexpaprika.com/api/pricing)
and the [endpoint reference](https://docs.dexpaprika.com/api-reference/tokens/get-ohlcv-data-for-a-token).

#### Get a technical indicator for a pool

```python
# RSI on the last six hours of hourly candles, no key required
rsi = client.pools.get_indicator(
    network_id="ethereum",
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    indicator="rsi",
    interval="1h",
    start="-6h",
)
for point in rsi.data:
    print(f"- {point.timestamp}: {point.value:.2f}")
```

`indicator` is `rsi`, `ema`, `macd`, `bbands` or `vwap`. Only the parameters
you pass are sent, so leaving `interval`, `period` and the rest unset gets the
server's own defaults rather than this SDK's. `period` applies to rsi, ema,
bbands and vwap; `fast_period`, `slow_period` and `signal_period` apply to
macd only; `std_dev` applies to bbands only. Passing a parameter that belongs
to a different indicator raises `requests.HTTPError` with status 400 naming
the parameter.

Each `IndicatorDataPoint` carries `timestamp` plus whichever fields the
indicator computes: `value` for rsi, ema and vwap; `macd`, `signal` and
`histogram` for macd; `upper`, `middle` and `lower` for bbands. Pagination is
cursor-based through `rsi.has_next_page` and `rsi.next_cursor`, same as OHLCV
and search. All five indicators are available on every plan, keyless
included, with the same interval and history limits as
`pools.get_ohlcv()` for your plan; see
[rate limits](https://docs.dexpaprika.com/knowledge-base/rate-limits) and
[current plans](https://dexpaprika.com/api/pricing) rather than a number
here, since both move. Tutorial:
[technical indicators](https://docs.dexpaprika.com/tutorials/technical-indicators).

```python
# MACD with explicit periods
macd = client.pools.get_indicator(
    network_id="ethereum",
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
    indicator="macd",
    interval="1h",
    fast_period=12,
    slow_period=26,
    signal_period=9,
)
latest = macd.data[-1]
print(f"MACD {latest.macd:.4f}, signal {latest.signal:.4f}, histogram {latest.histogram:.4f}")
```

#### Get a technical indicator for a token

```python
client = DexPaprikaClient(
    api_key="api_your_dev_or_pro_key",
    base_url="https://api-pro.dexpaprika.com",
)
rsi = client.tokens.get_indicator(
    network_id="ethereum",
    token_address="0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2",  # WETH
    indicator="rsi",
    interval="1h",
)
```

Same parameters and response shape as the pool version, called through
`client.tokens.get_indicator()` against
`/networks/{network}/tokens/{token_address}/indicators`. This endpoint
requires a Dev, Pro or Enterprise plan; a keyless or free-key call gets HTTP
403 with the required plan named in the message. See the
[reference](https://docs.dexpaprika.com/api-reference/tokens/get-a-technical-indicator-for-a-token)
and [get keys](https://console.dexpaprika.com).

#### Get top tokens on a network

```python
# Get top tokens by volume on Ethereum
# The flat search shape identifies a token by `address` (no name/symbol); rows
# are under `results`.
top = client.tokens.get_top("ethereum", order_by="volume_24h", limit=5)
for token in top.results:
    print(f"- {token.address}: ${token.price_usd or 0:.4f} (24h vol: ${token.volume_usd_24h or 0:,.0f})")
```

#### Filter tokens by criteria

```python
# Find tokens with high volume and FDV
filtered = client.tokens.filter(
    network_id="ethereum",
    volume_24h_min=100000,
    fdv_min=1000000,
    limit=10
)
for token in filtered.results:
    print(f"- {token.address}: ${token.volume_usd_24h or 0:,.0f} vol, ${token.fdv_usd or 0:,.0f} FDV")
```

#### Get batch prices for multiple tokens

This endpoint needs an API key. A free key is enough and works on the default host; without one the API answers 403 `plan_required`, which the SDK raises as `ApiHTTPError`. Get a free key in the [console](https://console.dexpaprika.com), and see the [plans](https://dexpaprika.com/api/pricing).

```python
# Get prices for WETH and USDC in one request
client = DexPaprikaClient(api_key="api_your_key_here")
prices = client.tokens.get_multi_prices(
    network_id="ethereum",
    tokens=[
        "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2",  # WETH
        "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",  # USDC
    ]
)
for p in prices:
    print(f"- {p.id}: ${p.price_usd:.4f}")
```

#### Get tokens and pools by search query

```python
# Search for "bitcoin" across the ecosystem
search_results = client.search.search("bitcoin")
print(f"Found {len(search_results.tokens)} tokens and {len(search_results.pools)} pools")
```

### Caching System

The SDK includes an intelligent caching system that helps reduce API calls and improve performance:

```python
# Caching is enabled by default for all GET requests
# First request will be fetched from the API
networks = client.networks.list()

# Subsequent requests will use the cached data (faster)
cached_networks = client.networks.list()

# You can skip the cache when you need fresh data
fresh_networks = client.networks._get("/networks", skip_cache=True)

# Clear the entire cache
client.clear_cache()

# Clear cache only for specific endpoints
client.clear_cache(endpoint_prefix="/networks")
```

Different types of data have different cache durations:
- Network data: 24 hours
- Pool data: 5 minutes
- Token data: 10 minutes
- Statistics: 15 minutes
- Other data: 5 minutes (default)

### Retry with Backoff

The SDK automatically retries failed API requests with exponential backoff:

```python
# Create a client with custom retry settings
client = DexPaprikaClient(
    max_retries=4,  # Number of retry attempts (default: 4)
    backoff_times=[0.1, 0.5, 1.0, 5.0]  # Backoff times in seconds
)

# All API requests will now use these retry settings
# The SDK will retry automatically on connection errors and server errors (5xx)
```

Default retry behavior:
- Retries up to 4 times on connection errors, timeouts, and server errors (5xx)
- Uses backoff intervals of 100ms, 500ms, 1s, and 5s with random jitter
- Does not retry on client errors (4xx) like 404 or 403

### Parameter Validation

The SDK automatically validates parameters before making API requests to help you avoid errors:

```python
# Invalid parameter examples will raise helpful error messages
try:
    # Invalid network ID
    client.pools.list_by_network(network_id="", limit=5)
except ValueError as e:
    print(e)  # "network_id is required"
    
try:
    # Invalid sort parameter
    client.pools.list(sort="invalid_sort")
except ValueError as e:
    print(e)  # "sort must be one of: asc, desc"
    
try:
    # Invalid limit parameter
    client.pools.list(limit=500)
except ValueError as e:
    print(e)  # "limit must be at most 100"
```

### Error Handling

Handle API errors gracefully by using try/except blocks:

```python
try:
    # Try to fetch pool details
    pool_details = client.pools.get_details(
        network_id="ethereum",
        pool_address="0xInvalidAddress"
    )
except Exception as e:
    if "404" in str(e):
        print("Pool not found")
    elif "429" in str(e):
        print("Rate limit exceeded")
    else:
        print(f"An error occurred: {e}")
```

### Working with Models

All API responses are converted to typed Pydantic models for easier access and better code reliability:

```python
# Get pool details
pool = client.pools.get_details(
    network_id="ethereum",
    pool_address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640"
)

# Access pool properties
print(f"Pool: {pool.tokens[0].symbol}/{pool.tokens[1].symbol}")
print(f"Volume (24h): ${pool.day.volume_usd:.2f}")
print(f"Transactions (24h): {pool.day.txns}")
print(f"Price: ${pool.last_price_usd:.4f}")

# Time interval data is available for multiple timeframes
print(f"1h price change: {pool.hour1.last_price_usd_change:.2f}%")
print(f"24h price change: {pool.day.last_price_usd_change:.2f}%")
```

## API Reference

The SDK provides the following main components:

- `NetworksAPI`: Access information about supported blockchain networks
- `PoolsAPI`: Query data about liquidity pools across networks, filter pools by metrics, technical indicators (rsi, ema, macd, bbands, vwap)
- `TokensAPI`: Access token information, top tokens, filter tokens, batch price lookups, technical indicators (Dev, Pro and Enterprise plans)
- `DexesAPI`: Get information about decentralized exchanges
- `SearchAPI`: Search for tokens, pools, and DEXes
- `UtilsAPI`: Utility endpoints like global statistics

## Publishing

For developers contributing to this package, here's how to publish a new version:

1. Update the version in `dexpaprika_sdk/__init__.py`
2. Update the `CHANGELOG.md`
3. Create a new release in GitHub
4. GitHub Actions will automatically build and publish to PyPI

## Development Setup

```bash
# Clone the repository
git clone https://github.com/coinpaprika/dexpaprika-sdk-python.git
cd dexpaprika-sdk-python

# Create a virtual environment (optional)
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dev dependencies
pip install -e ".[dev]"
```

## Running Tests

```bash
# Run tests with pytest
pytest

# Run with coverage
pytest --cov=dexpaprika_sdk tests/
```

## Resources

- [Official Documentation](https://docs.dexpaprika.com) - Comprehensive API reference
- [DexPaprika Website](https://dexpaprika.com) - Main product website
- [CoinPaprika](https://coinpaprika.com) - Related cryptocurrency data platform
- [Discord Community](https://discord.gg/DhJge5TUGM) - Get support and connect with other developers
- [PyPI Package](https://pypi.org/project/dexpaprika-sdk/) - Python package details

## More from CoinPaprika and DexPaprika

- MCP servers for AI assistants: [dexpaprika-mcp](https://github.com/coinpaprika/dexpaprika-mcp) for DEX data across 35 chains, [coinpaprika-mcp](https://github.com/coinpaprika/coinpaprika-mcp) for market data on 12,000+ coins
- Command line: [dexpaprika-cli](https://github.com/coinpaprika/dexpaprika-cli), [coinpaprika-cli](https://github.com/coinpaprika/coinpaprika-cli)
- DexPaprika SDKs: Python, [TypeScript](https://github.com/coinpaprika/dexpaprika-sdk-ts), [Go](https://github.com/coinpaprika/dexpaprika-sdk-go), [PHP](https://github.com/coinpaprika/dexpaprika-sdk-php), [Rust](https://github.com/coinpaprika/dexpaprika-sdk-rust)
- CoinPaprika clients: [Node.js](https://github.com/coinpaprika/coinpaprika-api-nodejs-client), [Python](https://github.com/coinpaprika/coinpaprika-api-python-client), [Go](https://github.com/coinpaprika/coinpaprika-api-go-client), [Swift](https://github.com/coinpaprika/coinpaprika-api-swift-client), [Kotlin](https://github.com/coinpaprika/coinpaprika-api-kotlin-client), [PHP](https://github.com/coinpaprika/coinpaprika-api-php-client)
- [Claude Code skills](https://github.com/coinpaprika/skills) for both APIs

If this project saves you time, a star on GitHub helps other developers find it.

## License

MIT License 