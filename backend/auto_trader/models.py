from datetime import datetime, timezone
from pydantic import BaseModel, Field, field_validator

class Candle(BaseModel):
    timestamp: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float = Field(default=0, ge=0)

    @field_validator("timestamp")
    @classmethod
    def timestamp_utc(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

class MarketSnapshot(BaseModel):
    symbol: str
    candles: list[Candle]
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "unknown"

class GateResult(BaseModel):
    name: str
    passed: bool
    score: float = 0.0
    detail: str

class Signal(BaseModel):
    symbol: str
    direction: str
    score: float
    confidence_label: str
    eligible: bool
    reasons: list[str]
    gates: list[GateResult]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    entry_reference: float | None = None
    pattern_matches: list[dict] = Field(default_factory=list)
    strategy_matches: list[dict] = Field(default_factory=list)
    ensemble: dict = Field(default_factory=dict)

class Position(BaseModel):
    id: int
    symbol: str
    direction: str
    stake: float
    entry_price: float
    opened_at: datetime
    status: str = "open"
    exit_price: float | None = None
    closed_at: datetime | None = None
    pnl: float = 0.0
    unrealized_pnl: float = 0.0

class BacktestTrade(BaseModel):
    symbol: str
    direction: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    gross_return_pct: float
    net_return_pct: float
    pnl: float
    signal_score: float
    exit_reason: str = "expiry"

class BacktestResult(BaseModel):
    symbol: str
    trades: int
    wins: int
    losses: int
    win_rate_pct: float
    net_return_pct: float
    profit_factor: float | None
    max_drawdown_pct: float
    expectancy_per_trade: float
    start_balance: float
    end_balance: float
    warnings: list[str] = Field(default_factory=list)
    trade_log: list[BacktestTrade] = Field(default_factory=list)

class Dashboard(BaseModel):
    running: bool
    mode: str
    balance: float
    equity: float
    realized_pnl: float
    daily_pnl: float
    signals: list[Signal]
    positions: list[Position]
    message: str
    data_source: str
