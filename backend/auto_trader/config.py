from pydantic import BaseModel, Field, model_validator
from typing import Literal

class Settings(BaseModel):
    mode: Literal["paper"] = "paper"
    scan_interval_seconds: int = Field(default=10, ge=1, le=3600)
    watchlist: list[str] = ["EURUSD", "GBPUSD", "USDJPY"]
    initial_balance: float = Field(default=1000.0, gt=0)
    stake_fraction: float = Field(default=0.005, gt=0, le=0.05)
    max_total_exposure_fraction: float = Field(default=0.05, gt=0, le=0.50)
    max_daily_loss_fraction: float = Field(default=0.03, gt=0, le=0.20)
    max_open_positions: int = Field(default=1, ge=1, le=20)
    min_signal_score: float = Field(default=75.0, ge=0, le=100)
    max_spread_bps: float = Field(default=8.0, gt=0)
    max_volatility_pct: float = Field(default=0.8, gt=0)
    min_volatility_pct: float = Field(default=0.00001, gt=0)
    max_data_age_seconds: int = Field(default=180, ge=1)
    session_hours: float = Field(default=1.0, ge=0.1, le=24)
    paper_expiry_seconds: int = Field(default=300, ge=10, le=86400)
    paper_stop_loss_pct: float = Field(default=0.25, gt=0, le=10)
    paper_take_profit_pct: float = Field(default=0.40, gt=0, le=10)
    estimated_fee_bps: float = Field(default=1.0, ge=0, le=100)
    estimated_slippage_bps: float = Field(default=0.5, ge=0, le=100)
    max_consecutive_losses: int = Field(default=4, ge=1, le=50)
    cooldown_after_loss_seconds: int = Field(default=300, ge=0, le=86400)
    allow_synthetic_paper_trades: bool = False
    min_calibration_samples: int = Field(default=30, ge=5, le=1000)
    min_calibrated_win_rate_pct: float = Field(default=55.0, ge=0, le=100)
    require_calibrated_edge: bool = False
    @model_validator(mode="after")
    def validate_watchlist(self):
        self.watchlist=list(dict.fromkeys(x.strip().upper() for x in self.watchlist if x.strip()))
        if not self.watchlist: raise ValueError("watchlist must contain at least one symbol")
        return self

def settings_from_env() -> Settings:
    import os
    def flag(name,default=False): return os.getenv(name,"1" if default else "0").strip().lower() in {"1","true","yes","on"}
    values={}
    mapping={"AUTO_TRADER_SCAN_INTERVAL":("scan_interval_seconds",int),"AUTO_TRADER_INITIAL_BALANCE":("initial_balance",float),"AUTO_TRADER_STAKE_FRACTION":("stake_fraction",float),"AUTO_TRADER_MAX_TOTAL_EXPOSURE":("max_total_exposure_fraction",float),"AUTO_TRADER_MAX_DAILY_LOSS":("max_daily_loss_fraction",float),"AUTO_TRADER_MAX_OPEN_POSITIONS":("max_open_positions",int),"AUTO_TRADER_MIN_SCORE":("min_signal_score",float),"AUTO_TRADER_MAX_SPREAD_BPS":("max_spread_bps",float),"AUTO_TRADER_MAX_VOLATILITY_PCT":("max_volatility_pct",float),"AUTO_TRADER_MIN_VOLATILITY_PCT":("min_volatility_pct",float),"AUTO_TRADER_MAX_DATA_AGE":("max_data_age_seconds",int),"AUTO_TRADER_SESSION_HOURS":("session_hours",float),"AUTO_TRADER_PAPER_EXPIRY_SECONDS":("paper_expiry_seconds",int),"AUTO_TRADER_STOP_LOSS_PCT":("paper_stop_loss_pct",float),"AUTO_TRADER_TAKE_PROFIT_PCT":("paper_take_profit_pct",float),"AUTO_TRADER_FEE_BPS":("estimated_fee_bps",float),"AUTO_TRADER_SLIPPAGE_BPS":("estimated_slippage_bps",float),"AUTO_TRADER_MAX_CONSECUTIVE_LOSSES":("max_consecutive_losses",int),"AUTO_TRADER_COOLDOWN_SECONDS":("cooldown_after_loss_seconds",int),"AUTO_TRADER_MIN_CALIBRATION_SAMPLES":("min_calibration_samples",int),"AUTO_TRADER_MIN_CALIBRATED_WIN_RATE":("min_calibrated_win_rate_pct",float)}
    for env,(field,cast) in mapping.items():
        raw=os.getenv(env)
        if raw is not None and raw.strip(): values[field]=cast(raw)
    watchlist=os.getenv("AUTO_TRADER_WATCHLIST")
    if watchlist: values["watchlist"]=[x.strip() for x in watchlist.split(",") if x.strip()]
    values["allow_synthetic_paper_trades"]=flag("AUTO_TRADER_ALLOW_SYNTHETIC_PAPER",False)
    values["require_calibrated_edge"]=flag("AUTO_TRADER_REQUIRE_CALIBRATED_EDGE",False)
    return Settings(**values)
