import numpy as np
import pandas as pd
from .models import Candle

def series(candles: list[Candle]) -> pd.Series:
    return pd.Series([c.close for c in candles],dtype=float)
def ema(values: pd.Series,period:int)->float:
    return float(values.ewm(span=period,adjust=False).mean().iloc[-1])
def rsi(values:pd.Series,period:int=14)->float:
    delta=values.diff().dropna()
    if len(delta)<period:return 50.0
    gain=delta.clip(lower=0).ewm(alpha=1/period,adjust=False).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/period,adjust=False).mean()
    gl,ll=float(gain.iloc[-1]),float(loss.iloc[-1])
    if ll==0:return 100.0 if gl>0 else 50.0
    if gl==0:return 0.0
    return 100.0-100.0/(1.0+gl/ll)
def volatility_pct(values:pd.Series,window:int=20)->float:
    returns=values.pct_change().dropna().tail(window)
    return float(returns.std(ddof=0)*100) if len(returns)>=5 else 0.0
def trend_direction(values:pd.Series)->str:
    if len(values)<30:return "none"
    fast,slow=ema(values,9),ema(values,21)
    if fast>slow and values.iloc[-1]>fast:return "up"
    if fast<slow and values.iloc[-1]<fast:return "down"
    return "none"
def candle_quality(candles:list[Candle])->float:
    if len(candles)<3:return 0.0
    c=candles[-1]; span=max(c.high-c.low,1e-12); body=abs(c.close-c.open)/span; loc=(c.close-c.low)/span
    return float(max(0,min(1,.5*body+.5*(loc if c.close>=c.open else 1-loc))))
def atr_pct(candles:list[Candle],period:int=14)->float:
    if len(candles)<period+1:return 0.0
    trs=[max(cur.high-cur.low,abs(cur.high-prev.close),abs(cur.low-prev.close)) for prev,cur in zip(candles[-period-1:-1],candles[-period:])]
    return float(np.mean(trs)/candles[-1].close*100)
