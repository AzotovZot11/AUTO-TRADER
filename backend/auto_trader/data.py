"""Market data adapters. Demo is synthetic; CSV and Stooq are research sources."""
from datetime import datetime,timedelta,timezone
import csv,io,random,re
from pathlib import Path
import httpx
from .models import Candle,MarketSnapshot

def _validate_symbol(symbol:str)->str:
    value=symbol.strip().upper()
    if not re.fullmatch(r'[A-Z0-9._-]{1,32}',value):raise ValueError('Invalid market symbol format')
    return value


def _validate_candles(candles:list[Candle],symbol:str)->None:
    if len(candles)<2: raise ValueError(f'{symbol}: insufficient candles')
    for index,candle in enumerate(candles):
        if candle.low<=0 or candle.high<candle.low or candle.high<max(candle.open,candle.close) or candle.low>min(candle.open,candle.close):
            raise ValueError(f'{symbol}: invalid OHLC at candle {index}')
        if index and candle.timestamp<=candles[index-1].timestamp:
            raise ValueError(f'{symbol}: duplicate or out-of-order candle timestamp at row {index}')

class MarketDataProvider:
    name="abstract"
    async def get_snapshot(self,symbol:str)->MarketSnapshot: raise NotImplementedError

class DemoMarketDataProvider(MarketDataProvider):
    name="SYNTHETIC DEMO DATA"
    async def get_snapshot(self,symbol:str)->MarketSnapshot:
        seed=sum(map(ord,symbol))+int(datetime.now(timezone.utc).timestamp()//60); rng=random.Random(seed)
        base={"EURUSD":1.08,"GBPUSD":1.27,"USDJPY":149.0}.get(symbol,100.0)
        now=datetime.now(timezone.utc).replace(second=0,microsecond=0); price=base; candles=[]
        drift=rng.choice([-1,1])*base*.000035
        for i in range(120):
            change=drift+rng.gauss(0,base*.00012); op=price; close=max(base*.5,op+change); wick=abs(rng.gauss(0,base*.00006))
            candles.append(Candle(timestamp=now-timedelta(minutes=119-i),open=op,high=max(op,close)+wick,low=min(op,close)-wick,close=close,volume=rng.uniform(10,100))); price=close
        spread=base*.00002
        return MarketSnapshot(symbol=symbol,candles=candles,bid=price-spread/2,ask=price+spread/2,observed_at=datetime.now(timezone.utc),source=self.name)

class CsvMarketDataProvider(MarketDataProvider):
    name="LOCAL CSV"
    def __init__(self,directory:str):self.directory=Path(directory)
    async def get_snapshot(self,symbol:str)->MarketSnapshot:
        symbol=_validate_symbol(symbol)
        path=self.directory/f"{symbol}.csv"
        if not path.exists():raise FileNotFoundError(f"Missing quote file: {path}")
        with path.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))[-500:]
        candles=[Candle(timestamp=datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")),open=float(r["open"]),high=float(r["high"]),low=float(r["low"]),close=float(r["close"]),volume=float(r.get("volume") or 0)) for r in rows]
        if len(candles)<40:raise ValueError(f"{symbol}.csv requires at least 40 candles")
        _validate_candles(candles,symbol)
        last=candles[-1].close; spread=last*.00002
        return MarketSnapshot(symbol=symbol,candles=candles,bid=last-spread/2,ask=last+spread/2,observed_at=candles[-1].timestamp,source=self.name)

class StooqMarketDataProvider(MarketDataProvider):
    """Public delayed/daily research feed; not an executable quote source."""
    name="STOOQ PUBLIC DATA (DELAYED/RESEARCH)"
    def __init__(self,interval="d"):self.interval=interval
    async def get_snapshot(self,symbol:str)->MarketSnapshot:
        symbol=_validate_symbol(symbol)
        base=symbol.lower(); codes=[base+".fx",base] if len(base)==6 and base.isalpha() else [base]; rows=[]
        async with httpx.AsyncClient(timeout=15,headers={"User-Agent":"AUTO-TRADER-research/0.3"}) as client:
            for code in codes:
                response=await client.get(f"https://stooq.com/q/d/l/?s={code}&i={self.interval}"); response.raise_for_status()
                if "No data" not in response.text and len(response.text)>=30:
                    rows=list(csv.DictReader(io.StringIO(response.text)))[-500:]
                    if rows:break
        if len(rows)<40:raise ValueError(f"Stooq returned insufficient history for {symbol}")
        candles=[Candle(timestamp=datetime.fromisoformat(r["Date"]).replace(tzinfo=timezone.utc),open=float(r["Open"]),high=float(r["High"]),low=float(r["Low"]),close=float(r["Close"]),volume=float(r.get("Volume") or 0)) for r in rows]
        _validate_candles(candles,symbol)
        last=candles[-1].close; spread=last*.0001
        return MarketSnapshot(symbol=symbol,candles=candles,bid=last-spread/2,ask=last+spread/2,observed_at=candles[-1].timestamp,source=self.name)
