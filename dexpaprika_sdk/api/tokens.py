import warnings
from typing import Literal, Optional, Dict, Any, Set, List, Union

from .base import (
    path_segment,
    BaseAPI, map_token_sort_field, map_pool_sort_field, map_filter_params,
    TOKEN_FILTER_PARAM_MAP, VALID_INDICATOR_VALUES, VALID_INDICATOR_INTERVAL_VALUES,
)
from ..models.tokens import (
    TokenDetails, TokenSearchResponse, TokenPrice,
)
from ..models.pools import PoolSearchResponse, OHLCVRecord
from ..models.indicators import IndicatorResponse
from ..utils.perf import track_perf


class TokensAPI(BaseAPI):
    """API service for token-related endpoints."""

    # Valid values for common parameters
    VALID_SORT_VALUES: Set[str] = {"asc", "desc"}
    VALID_ORDER_BY_VALUES: Set[str] = {"volume_usd", "price_usd", "transactions", "last_price_change_usd_24h", "created_at"}
    VALID_INTERVAL_VALUES: Set[str] = {"1m", "5m", "10m", "15m", "30m", "1h", "6h", "12h", "24h"}
    
    @track_perf
    def get_details(self, network_id: str, token_address: str) -> TokenDetails:
        """
        Get detailed information about a specific token on a network.
        
        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            token_address: Token address or identifier
            
        Returns:
            Detailed information about the token
            
        Raises:
            ValueError: If any parameter is invalid
        """
        # Validate parameters
        self._validate_required("network_id", network_id)
        self._validate_required("token_address", token_address)
        
        data = self._get(f"/networks/{path_segment('network_id', network_id)}/tokens/{path_segment('token_address', token_address)}")
        return TokenDetails(**data)

    @track_perf
    def get_ohlcv(
        self,
        network_id: str,
        token_address: str,
        start: str,
        end: Optional[str] = None,
        limit: int = 10,
        interval: str = "24h",
    ) -> List[OHLCVRecord]:
        """
        Get OHLCV (Open-High-Low-Close-Volume) data for a token on a network.

        Backed by /networks/{network}/tokens/{token_address}/ohlcv. Unlike pool
        OHLCV, there is no ``inversed`` parameter here: the candle is a
        volume-weighted USD price across every pool the token trades in on that
        network, not a ratio between two tokens, so there is nothing to invert.
        Volume is USD traded across all of those pools. Same record shape as
        pool OHLCV, so this returns the same ``OHLCVRecord`` model.

        Requires a Dev, Pro or Enterprise plan, called on
        api-pro.dexpaprika.com. A keyless or free-key request gets HTTP 403.
        Reach api-pro by constructing the client with
        ``base_url="https://api-pro.dexpaprika.com"`` and a paid ``api_key``
        (or the DEXPAPRIKA_API_KEY environment variable); the key is sent as
        the whole Authorization header value. This SDK does not choose the
        host for you. Dev-plan history is limited to the last 30 days.

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            token_address: Token address or identifier
            start: Start time for historical data: a relative offset from now such as
                "-24h" or "-7d", RFC3339, yyyy-mm-dd, or a Unix timestamp.
            end: End time for historical data, same formats as start, such as "-1h"
            limit: Number of data points to retrieve, 1 to 1000 (server default 10)
            interval: Interval granularity for OHLCV data (1m, 5m, 10m, 15m, 30m, 1h, 6h, 12h, 24h);
                server default 24h

        Returns:
            List of OHLCV records (USD candles)

        Raises:
            ValueError: If any parameter is invalid
            requests.HTTPError: 403 when the calling plan does not include this
                endpoint; the message names the plan requirement. See
                https://docs.dexpaprika.com/api-reference/tokens/get-ohlcv-data-for-a-token
        """
        # Validate parameters
        self._validate_required("network_id", network_id)
        self._validate_required("token_address", token_address)
        self._validate_required("start", start)
        self._validate_range("limit", limit, min_val=1, max_val=1000)
        self._validate_enum("interval", interval, self.VALID_INTERVAL_VALUES)

        params = {
            "start": start,
            "end": end,
            "limit": limit,
            "interval": interval,
        }
        params = self._clean_params(params)

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/tokens/{path_segment('token_address', token_address)}/ohlcv", params=params)
        return [OHLCVRecord(**item) for item in data]

    @track_perf
    def get_pools(
        self,
        network_id: str,
        token_address: str,
        page: int = 0,
        limit: int = 10,
        sort: str = "desc",
        order_by: str = "volume_usd",
        address: Optional[str] = None,
        reorder: Optional[bool] = None,
        cursor: Optional[str] = None,
    ) -> PoolSearchResponse:
        """
        Get a list of top liquidity pools that contain a specific token on a network.

        Backed by /networks/{network}/pools/search with its token_address
        parameter (the old /tokens/{address}/pools endpoint was removed, HTTP
        410). The filter is network-scoped only: the cross-network /pools/search
        endpoint accepts token_address but silently ignores it, so a network is
        always required here. An unknown token address returns an empty result
        set, not an error.

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            token_address: Token address or identifier
            page: Accepted for backward compatibility. The search endpoint is
                cursor-paginated, so this value is ignored for the request.
            limit: Number of items per page (max 100)
            sort: Sort order ("asc" or "desc")
            order_by: Field to order by (legacy values such as "volume_usd" are
                mapped to canonical search fields automatically)
            address: Deprecated and ignored. The removed endpoint could filter
                by a second token (pair queries); /pools/search has no
                equivalent and repeating token_address is last-wins on the API
                side, not a pair filter. Filter the returned pools client-side
                to match a pair.
            reorder: Deprecated and ignored. The removed endpoint could flip
                the pool's pair perspective; /pools/search has no equivalent.
            cursor: Cursor for cursor-based pagination (from next_cursor)

        Returns:
            Cursor-paginated pool search response restricted to pools that
            contain the token

        Raises:
            ValueError: If any parameter is invalid

        Without an API key you get the first page; paging with cursor needs a
        key (a free key reads 5 pages per search).
        """
        # Validate parameters
        self._validate_required("network_id", network_id)
        self._validate_required("token_address", token_address)
        self._validate_range("page", page, min_val=0)
        self._validate_range("limit", limit, min_val=1, max_val=100)
        self._validate_enum("sort", sort, self.VALID_SORT_VALUES)

        if address is not None:
            warnings.warn(
                "The 'address' parameter of tokens.get_pools() is deprecated and "
                "ignored: /pools/search has no pair filter. Filter the returned "
                "pools client-side to match a pair.",
                DeprecationWarning,
                stacklevel=2,
            )
        if reorder is not None:
            warnings.warn(
                "The 'reorder' parameter of tokens.get_pools() is deprecated and "
                "ignored: /pools/search has no equivalent.",
                DeprecationWarning,
                stacklevel=2,
            )

        params = {
            "token_address": token_address,
            "limit": limit,
            "sort": sort,
            "order_by": map_pool_sort_field(order_by),
            "cursor": cursor,
        }
        params = self._clean_params(params)

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/pools/search", params=params)

        # ensure results exists
        if 'results' not in data:
            data['results'] = []

        return PoolSearchResponse(**data)

    @track_perf
    def get_top(
        self,
        network_id: str,
        page: int = 1,
        limit: int = 10,
        order_by: str = "volume_24h",
        sort: str = "desc",
        cursor: Optional[str] = None,
    ) -> TokenSearchResponse:
        """
        Get top tokens on a network ranked by volume, liquidity, or other metrics.

        Backed by /networks/{network}/tokens/search. Legacy sort-field values are
        mapped to the canonical search names automatically.

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            page: Accepted for backward compatibility. The search endpoint is
                cursor-paginated, so this value is ignored for the request.
            limit: Number of items per page (max 100)
            order_by: Field to order by (e.g., "volume_24h", "liquidity_usd", "txns_24h").
                Note: tokens/search cannot order by price; "price_usd" falls back
                to volume_usd_24h.
            sort: Sort direction ("asc" or "desc")
            cursor: Cursor for cursor-based pagination

        Returns:
            Cursor-paginated token search response

        Raises:
            ValueError: If any parameter is invalid

        Without an API key you get the first page; paging with cursor needs a
        key (a free key reads 5 pages per search).
        """
        self._validate_required("network_id", network_id)
        self._validate_range("page", page, min_val=1)
        self._validate_range("limit", limit, min_val=1, max_val=100)
        self._validate_enum("sort", sort, self.VALID_SORT_VALUES)

        params = {
            "limit": limit,
            "order_by": map_token_sort_field(order_by),
            "sort": sort,
            "cursor": cursor,
        }
        params = self._clean_params(params)

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/tokens/search", params=params)

        if 'results' not in data:
            data['results'] = []

        return TokenSearchResponse(**data)

    @track_perf
    def filter(
        self,
        network_id: str,
        page: int = 1,
        limit: int = 10,
        sort_by: str = "volume_24h",
        sort_dir: str = "desc",
        volume_24h_min: Optional[float] = None,
        volume_24h_max: Optional[float] = None,
        liquidity_usd_min: Optional[float] = None,
        fdv_min: Optional[float] = None,
        fdv_max: Optional[float] = None,
        txns_24h_min: Optional[int] = None,
        created_after: Optional[Union[int, str]] = None,
        created_before: Optional[Union[int, str]] = None,
        cursor: Optional[str] = None,
        price_change_percentage_24h_min: Optional[float] = None,
        price_change_percentage_24h_max: Optional[float] = None,
    ) -> TokenSearchResponse:
        """
        Filter tokens on a network by volume, liquidity, FDV, transactions, price move, and creation date.

        Backed by /networks/{network}/tokens/search. Legacy sort-field values and
        filter param names are mapped to the canonical search names automatically.

        The 24h price-change bounds are percentages and negative values are
        meaningful: ``price_change_percentage_24h_max=-30`` selects tokens down
        at least 30% on the day. Only the 24h window is filterable here. The
        endpoint accepts a 6h, 1h or 5m bound with HTTP 200 and then ignores it,
        so those three are deliberately not offered: passing one raises TypeError
        instead of returning an unfiltered page that looks filtered.

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            page: Accepted for backward compatibility. The search endpoint is
                cursor-paginated, so this value is ignored for the request.
            limit: Number of items per page (max 100)
            sort_by: Field to sort by (e.g., "volume_24h", "liquidity_usd", "fdv", "txns_24h")
            sort_dir: Sort direction ("asc" or "desc")
            volume_24h_min: Minimum 24h volume in USD
            volume_24h_max: Maximum 24h volume in USD
            liquidity_usd_min: Minimum liquidity in USD
            fdv_min: Minimum fully diluted valuation in USD
            fdv_max: Maximum fully diluted valuation in USD
            txns_24h_min: Minimum number of transactions in 24h
            created_after: Only tokens created at or after this time: a relative offset from now such as "-24h" or "-7d", Unix seconds, RFC3339 or YYYY-MM-DD
            created_before: Only tokens created at or before this time, same formats as created_after
            cursor: Cursor for cursor-based pagination
            price_change_percentage_24h_min: Minimum 24h price change, in percent
            price_change_percentage_24h_max: Maximum 24h price change, in percent

        Returns:
            Cursor-paginated token search response

        Raises:
            ValueError: If any parameter is invalid

        Without an API key you get the first page; paging with cursor needs a
        key (a free key reads 5 pages per search).
        """
        self._validate_required("network_id", network_id)
        self._validate_range("page", page, min_val=1)
        self._validate_range("limit", limit, min_val=1, max_val=100)
        self._validate_enum("sort_dir", sort_dir, self.VALID_SORT_VALUES)

        # Sort + pagination, using canonical search param names.
        params = {
            "limit": limit,
            "order_by": map_token_sort_field(sort_by),
            "sort": sort_dir,
            "cursor": cursor,
        }
        # Filter params, renamed from legacy to canonical search names.
        filters = {
            "volume_24h_min": volume_24h_min,
            "volume_24h_max": volume_24h_max,
            "liquidity_usd_min": liquidity_usd_min,
            "fdv_min": fdv_min,
            "fdv_max": fdv_max,
            "txns_24h_min": txns_24h_min,
            "created_after": created_after,
            "created_before": created_before,
            # Already canonical, so these pass through map_filter_params
            # untouched. 24h only: the shorter windows are accepted and ignored.
            "price_change_percentage_24h_min": price_change_percentage_24h_min,
            "price_change_percentage_24h_max": price_change_percentage_24h_max,
        }
        params.update(map_filter_params(filters, TOKEN_FILTER_PARAM_MAP))
        params = self._clean_params(params)

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/tokens/search", params=params)

        if 'results' not in data:
            data['results'] = []

        return TokenSearchResponse(**data)

    @track_perf
    def get_multi_prices(
        self,
        network_id: str,
        tokens: List[str],
    ) -> List[TokenPrice]:
        """
        Get batch prices for multiple tokens on a network.

        Needs an API key. A free key is enough, and it works on the default
        host (api.dexpaprika.com). Without one the API answers 403 with error
        "plan_required", raised as ApiHTTPError (error_code "plan_required",
        required_tier "free"). Get a free key at https://console.dexpaprika.com

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            tokens: List of token addresses (max 10)

        Returns:
            List of token prices

        Raises:
            ValueError: If any parameter is invalid
        """
        self._validate_required("network_id", network_id)
        if not tokens or len(tokens) == 0:
            raise ValueError("tokens list is required and must not be empty")
        if len(tokens) > 10:
            raise ValueError("tokens list must contain at most 10 addresses")

        params = {"tokens": ",".join(tokens)}

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/multi/prices", params=params)
        return [TokenPrice(**item) for item in data]

    @track_perf
    def get_indicator(
        self,
        network_id: str,
        token_address: str,
        indicator: Literal["rsi", "ema", "macd", "bbands", "vwap"],
        interval: Optional[Literal[
            "1m", "5m", "10m", "15m", "30m", "1h", "6h", "12h", "24h", "1d",
        ]] = None,
        limit: Optional[int] = None,
        start: Optional[str] = None,
        end: Optional[str] = None,
        cursor: Optional[str] = None,
        period: Optional[int] = None,
        fast_period: Optional[int] = None,
        slow_period: Optional[int] = None,
        signal_period: Optional[int] = None,
        std_dev: Optional[float] = None,
    ) -> IndicatorResponse:
        """
        Get a technical indicator for a token via GET
        /networks/{network}/tokens/{token_address}/indicators.

        Requires a Dev, Pro or Enterprise plan, called on
        api-pro.dexpaprika.com. A keyless or free-key request gets HTTP 403
        with ``required_tier: dev`` in the error body. Reach api-pro by
        constructing the client with
        ``base_url="https://api-pro.dexpaprika.com"`` and a paid ``api_key``
        (or the DEXPAPRIKA_API_KEY environment variable); the key is sent as
        the whole Authorization header value. This SDK does not choose the
        host for you.

        Only the parameters you pass are sent. ``period`` applies to rsi, ema,
        bbands and vwap, not macd; ``fast_period``, ``slow_period`` and
        ``signal_period`` apply to macd only; ``std_dev`` applies to bbands
        only. The API rejects a parameter that belongs to a different
        indicator with HTTP 400, naming the parameter. Leave interval, period
        and the others unset to get the server's own defaults rather than
        this SDK's; do not combine ``cursor`` with ``start``.

        Args:
            network_id: Network ID (e.g., "ethereum", "solana")
            token_address: Token address or identifier
            indicator: "rsi", "ema", "macd", "bbands" or "vwap"
            interval: Candle interval (1m, 5m, 10m, 15m, 30m, 1h, 6h, 12h,
                24h, 1d). "1d" is an alias for "24h". Server default: 24h.
            limit: Number of data points to retrieve, 1 to 1000 (server
                default 100)
            start: Start time for historical data: a relative offset from now
                such as "-24h" or "-7d", Unix seconds, RFC3339, or
                "YYYY-MM-DD". First candle.
            end: End time for historical data, same formats as start.
                Exclusive, server default now.
            cursor: ``next_cursor`` from a previous page. Do not combine with
                start.
            period: Lookback period, 1 to 200. rsi default 14, ema default
                20, bbands default 20, vwap default 14. Not accepted by macd.
            fast_period: macd only, 1 to 200, default 12
            slow_period: macd only, 2 to 200, default 26, must exceed
                fast_period
            signal_period: macd only, 1 to 200, default 9
            std_dev: bbands only, greater than 0 and at most 10, default 2

        Returns:
            The indicator response: the parameters the API used and the
            computed data points, oldest first

        Raises:
            ValueError: If any parameter is invalid
            requests.HTTPError: 400 for a missing or unsupported parameter, or
                a range too short to compute; 403 when the calling plan does
                not cover this endpoint, naming the required plan; 404 when
                the token does not exist. See
                https://docs.dexpaprika.com/api-reference/tokens/get-a-technical-indicator-for-a-token
        """
        # Validate parameters
        self._validate_required("network_id", network_id)
        self._validate_required("token_address", token_address)
        self._validate_required("indicator", indicator)
        self._validate_enum("indicator", indicator, VALID_INDICATOR_VALUES)
        self._validate_enum("interval", interval, VALID_INDICATOR_INTERVAL_VALUES)
        self._validate_range("limit", limit, min_val=1, max_val=1000)
        self._validate_range("period", period, min_val=1, max_val=200)
        self._validate_range("fast_period", fast_period, min_val=1, max_val=200)
        self._validate_range("slow_period", slow_period, min_val=2, max_val=200)
        self._validate_range("signal_period", signal_period, min_val=1, max_val=200)
        if std_dev is not None:
            if std_dev <= 0:
                raise ValueError("std_dev must be greater than 0")
            self._validate_range("std_dev", std_dev, max_val=10)
        if cursor is not None and start is not None:
            raise ValueError("cursor cannot be combined with start")

        params = {
            "indicator": indicator,
            "interval": interval,
            "limit": limit,
            "start": start,
            "end": end,
            "cursor": cursor,
            "period": period,
            "fast_period": fast_period,
            "slow_period": slow_period,
            "signal_period": signal_period,
            "std_dev": std_dev,
        }
        params = self._clean_params(params)

        data = self._get(f"/networks/{path_segment('network_id', network_id)}/tokens/{path_segment('token_address', token_address)}/indicators", params=params)
        return IndicatorResponse(**data)