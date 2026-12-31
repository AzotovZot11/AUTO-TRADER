"""Chronological train/validation/test evaluation without random shuffling."""
from .backtest import Backtester
from .config import Settings
from .models import Candle

def walk_forward_report(symbol:str,candles:list[Candle],settings:Settings,start_balance:float=1000,spread_bps:float|None=None,fee_bps:float|None=None,expiry_bars:int=5,warmup:int=60):
    if len(candles)<warmup*3+expiry_bars+30:raise ValueError(f"Need at least {warmup*3+expiry_bars+30} candles for walk-forward")
    n=len(candles); a=int(n*.6); b=int(n*.8); engine=Backtester(settings)
    train=engine.run(symbol,candles[:a],start_balance,spread_bps,fee_bps,expiry_bars,warmup)
    validation=engine.run(symbol,candles[a-warmup:b],start_balance,spread_bps,fee_bps,expiry_bars,warmup)
    test=engine.run(symbol,candles[b-warmup:],start_balance,spread_bps,fee_bps,expiry_bars,warmup)
    return {"symbol":symbol,"split":{"train_rows":a,"validation_rows":b-a,"test_rows":n-b,"method":"chronological 60/20/20; prior-window warmup only"},"train":train.model_dump(mode='json'),"validation":validation.model_dump(mode='json'),"test":test.model_dump(mode='json'),"assessment":"Validation and test are later chronological windows. No parameters were fitted on them; positive results do not prove a persistent edge.","warnings":["Never shuffle time series.","Verify on other sources and periods with realistic execution assumptions.","Small samples do not support reliable probability estimates."]}
