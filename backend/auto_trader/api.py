import os,secrets,csv,io
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI,HTTPException
from fastapi.responses import StreamingResponse,JSONResponse
from pydantic import BaseModel,Field
from .engine import TradingEngine
from .config import settings_from_env
from .data import DemoMarketDataProvider,CsvMarketDataProvider,StooqMarketDataProvider
from .backtest import Backtester
from .models import Candle
from .performance import performance_report
from .walk_forward import walk_forward_report

load_dotenv(Path(__file__).resolve().parents[1]/'.env')
settings=settings_from_env();source=os.getenv("AUTO_TRADER_DATA_SOURCE","demo").lower()
if source=="csv":provider=CsvMarketDataProvider(os.getenv("AUTO_TRADER_CSV_DIR","market_data"))
elif source=="stooq":provider=StooqMarketDataProvider(os.getenv("AUTO_TRADER_STOOQ_INTERVAL","d"))
elif source=="demo":provider=DemoMarketDataProvider()
else:raise RuntimeError(f"Unsupported AUTO_TRADER_DATA_SOURCE={source!r}; choose demo, csv or stooq")
engine=TradingEngine(settings=settings,provider=provider)
app=FastAPI(title="AUTO TRADER Local API",version="0.3.0",description="Platform-independent research and paper trading. Live execution is disabled.")
@app.middleware("http")
async def optional_api_key(request,call_next):
    expected=os.getenv("AUTO_TRADER_API_KEY","")
    if expected and request.url.path not in ("/api/health",) and not secrets.compare_digest(request.headers.get("x-api-key",""),expected):
        return JSONResponse(status_code=401,content={"detail":"API key required"})
    return await call_next(request)
class CashRequest(BaseModel):amount:float=Field(gt=0);note:str=""
class StartRequest(BaseModel):session_hours:float=Field(default=1,ge=.1,le=24)
class BacktestRequest(BaseModel):
    symbol:str=Field(min_length=1,max_length=32);candles:list[Candle];start_balance:float=Field(default=1000,gt=0)
    spread_bps:float|None=Field(default=None,ge=0,le=1000);fee_bps:float|None=Field(default=None,ge=0,le=1000)
    expiry_bars:int=Field(default=5,ge=1,le=100);warmup:int=Field(default=60,ge=40,le=1000)
@app.get('/api/health')
def health():return {"ok":True,"version":"0.3.0","mode":"paper-only"}
@app.get('/api/status')
def status():return engine.dashboard()
@app.get('/api/settings')
def get_settings():return settings.model_dump()
@app.post('/api/start')
async def start(req:StartRequest=StartRequest()):
    try:await engine.start(req.session_hours);return engine.dashboard()
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/stop')
async def stop():await engine.stop();return engine.dashboard()
@app.post('/api/kill')
async def kill():return await engine.activate_kill_switch()
@app.post('/api/kill/reset')
def reset_kill():return engine.reset_kill_switch()
@app.post('/api/scan')
async def scan():await engine.scan_once();return engine.dashboard()
@app.get('/api/trades')
def trades(limit:int=100):return engine.ledger.trades(limit)
@app.get('/api/cash-events')
def cash_events():return engine.ledger.cash_events()
@app.get('/api/audit')
def audit(limit:int=200):return engine.ledger.audit_log(max(1,min(1000,limit)))
@app.get('/api/performance')
def performance():return performance_report(engine.ledger)
@app.get('/api/export/trades.csv')
def export_trades():
    rows=engine.ledger.trades(1000);buf=io.StringIO();fields=list(rows[0].keys()) if rows else ['id','symbol','direction','stake','entry','opened','status','exit','closed','pnl','mode','score','reason']
    writer=csv.DictWriter(buf,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    return StreamingResponse(iter([buf.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=auto_trader_trades.csv'})
@app.post('/api/deposit')
def deposit(req:CashRequest):
    try:engine.ledger.cash_event('deposit',req.amount,req.note);return engine.dashboard()
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/withdrawal')
def withdrawal(req:CashRequest):
    try:engine.ledger.cash_event('withdrawal',req.amount,req.note);return engine.dashboard()
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/backtest')
def backtest(req:BacktestRequest):
    try:return Backtester(settings).run(req.symbol.upper(),req.candles,req.start_balance,req.spread_bps,req.fee_bps,req.expiry_bars,req.warmup).model_dump(mode='json')
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/backtest/stress')
def backtest_stress(req:BacktestRequest):
    try:return Backtester(settings).stress_test(req.symbol.upper(),req.candles,req.start_balance,req.expiry_bars,req.warmup)
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/backtest/walk-forward')
def backtest_walk_forward(req:BacktestRequest):
    try:return walk_forward_report(req.symbol.upper(),req.candles,settings,req.start_balance,req.spread_bps,req.fee_bps,req.expiry_bars,req.warmup)
    except ValueError as e:raise HTTPException(400,str(e))
@app.post('/api/backtest/source/{symbol}')
async def backtest_source(symbol:str,expiry_bars:int=5,start_balance:float=1000):
    if provider.name.startswith('SYNTHETIC'):raise HTTPException(400,'Backtest on synthetic data is disabled; choose CSV or Stooq.')
    try:
        snap=await provider.get_snapshot(symbol.upper())
        return Backtester(settings).run(symbol.upper(),snap.candles,start_balance,expiry_bars=expiry_bars).model_dump(mode='json')
    except ValueError as e:raise HTTPException(400,str(e))
    except Exception as e:raise HTTPException(502,f'Data source error: {e}')
@app.get('/api/capabilities')
def capabilities():return {"live_execution":False,"paper_trading":True,"backtesting":True,"supported_data_sources":["demo","csv","stooq"],"active_data_source":provider.name,"note":"Stooq may be delayed/daily and is not an executable quote feed. CSV files must contain completed OHLCV candles."}
