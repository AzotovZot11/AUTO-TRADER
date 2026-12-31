from datetime import datetime,timedelta,timezone
import asyncio,math
import pytest
from auto_trader.config import Settings
from auto_trader.data import DemoMarketDataProvider
from auto_trader.strategy import SixLevelAnalyzer
from auto_trader.ledger import Ledger
from auto_trader.backtest import Backtester
from auto_trader.models import Candle,MarketSnapshot
from auto_trader.risk import RiskManager
from auto_trader.engine import TradingEngine

def test_demo_feed_is_marked_synthetic():
    snap=asyncio.run(DemoMarketDataProvider().get_snapshot('EURUSD'))
    assert 'SYNTHETIC' in snap.source and len(snap.candles)==120

def test_analyzer_has_six_gates_and_score_is_not_probability():
    snap=asyncio.run(DemoMarketDataProvider().get_snapshot('EURUSD'));signal=SixLevelAnalyzer(Settings()).analyze(snap)
    assert len(signal.gates)==6 and 'не вероятность' in signal.confidence_label.lower()
    assert isinstance(signal.pattern_matches,list) and isinstance(signal.ensemble,dict)

def test_analyzer_rejects_bad_candle_order():
    snap=asyncio.run(DemoMarketDataProvider().get_snapshot('EURUSD'));snap.candles[-1].timestamp=snap.candles[-2].timestamp
    sig=SixLevelAnalyzer(Settings()).analyze(snap)
    assert not sig.gates[0].passed and not sig.eligible

def test_ledger_cash_trade_and_no_double_close(tmp_path):
    ledger=Ledger(str(tmp_path/'ledger.sqlite'),1000);assert ledger.balance()==1000;ledger.cash_event('deposit',100,'test')
    trade=ledger.open_trade('EURUSD','up',10,1.1,82);assert ledger.close_trade(trade,1.11,2.0,'test');assert not ledger.close_trade(trade,1.12,3.0,'duplicate')
    assert ledger.balance()==1102
    with pytest.raises(ValueError):ledger.cash_event('withdrawal',1200)
    assert ledger.realized_pnl()==2

def test_backtest_rejects_unsorted_candles():
    now=datetime.now(timezone.utc);candles=[Candle(timestamp=now+timedelta(minutes=i),open=1+i*.001,high=1.01+i*.001,low=.99+i*.001,close=1+i*.001) for i in range(100)]
    candles[50].timestamp=candles[49].timestamp
    with pytest.raises(ValueError):Backtester(Settings()).run('TEST',candles)

def test_backtest_returns_reproducible_metrics():
    now=datetime(2024,1,1,tzinfo=timezone.utc);candles=[];price=1.1
    for i in range(500):
        drift=.000015 if (i//80)%2==0 else -.000015;op=price;close=price+drift+math.sin(i*.7)*.00008
        candles.append(Candle(timestamp=now+timedelta(minutes=i),open=op,high=max(op,close)+.00003,low=min(op,close)-.00003,close=close,volume=100));price=close
    result=Backtester(Settings()).run('TEST',candles)
    assert result.trades>=0 and 0<=result.win_rate_pct<=100 and result.start_balance==1000 and len(result.warnings)>=3

def test_engine_blocks_synthetic_paper_trades_by_default(tmp_path):
    engine=TradingEngine(Settings(),DemoMarketDataProvider(),Ledger(str(tmp_path/'l.db'),1000));asyncio.run(engine.scan_once())
    assert engine.ledger.positions()==[] and ('синтетические данные' in engine.message or 'Сделок нет' in engine.message)

def test_risk_stake_is_fraction_of_balance(tmp_path):
    ledger=Ledger(str(tmp_path/'risk.db'),2000);risk=RiskManager(Settings(stake_fraction=.01),ledger)
    assert risk.approve()[0] and risk.stake()==20

def test_walk_forward_uses_chronological_windows():
    from auto_trader.walk_forward import walk_forward_report
    now=datetime(2024,1,1,tzinfo=timezone.utc);rng=__import__('random').Random(5);price=1.1;candles=[]
    for i in range(1200):
        delta=.000012+rng.gauss(0,.00004)+math.sin(i*.55)*.000015;op=price;close=price+delta;wick=.00001
        candles.append(Candle(timestamp=now+timedelta(minutes=i),open=op,high=max(op,close)+wick,low=min(op,close)-wick,close=close,volume=100));price=close
    report=walk_forward_report('EURUSD',candles,Settings())
    assert report['split']['method'].startswith('chronological') and report['test']['start_balance']==1000

def test_paper_engine_opens_on_eligible_non_demo_feed(tmp_path):
    from auto_trader.data import MarketDataProvider
    class FixedProvider(MarketDataProvider):
        name='TEST QUOTES'
        async def get_snapshot(self,symbol):
            rng=__import__('random').Random(5);now=datetime.now(timezone.utc).replace(second=0,microsecond=0);price=1.1;candles=[]
            for i in range(120):
                delta=.000012+rng.gauss(0,.00004)+math.sin(i*.55)*.000015;op=price;close=price+delta;wick=.00001
                candles.append(Candle(timestamp=now-timedelta(minutes=119-i),open=op,high=max(op,close)+wick,low=min(op,close)-wick,close=close,volume=100));price=close
            return MarketSnapshot(symbol=symbol,candles=candles,bid=price-.000001,ask=price+.000001,observed_at=datetime.now(timezone.utc),source=self.name)
    settings=Settings(watchlist=['EURUSD']);ledger=Ledger(str(tmp_path/'engine.db'),1000);engine=TradingEngine(settings,FixedProvider(),ledger)
    asyncio.run(engine.scan_once());assert len(ledger.positions())==1 and ledger.positions()[0].stake==pytest.approx(5)

def test_csv_provider_reads_ohlc_data(tmp_path):
    from auto_trader.data import CsvMarketDataProvider
    now=datetime.now(timezone.utc).replace(second=0,microsecond=0);lines=['timestamp,open,high,low,close,volume'];price=1.1
    for i in range(45):
        stamp=(now-timedelta(minutes=44-i)).isoformat();lines.append(f'{stamp},{price},{price+.0002},{price-.0002},{price+.00005},100');price+=.00005
    (tmp_path/'EURUSD.csv').write_text('\n'.join(lines),encoding='utf-8');snap=asyncio.run(CsvMarketDataProvider(str(tmp_path)).get_snapshot('EURUSD'))
    assert len(snap.candles)==45 and snap.source=='LOCAL CSV'

def test_risk_manager_blocks_after_daily_loss(tmp_path):
    ledger=Ledger(str(tmp_path/'daily-risk.db'),1000);trade=ledger.open_trade('EURUSD','up',10,1.1);ledger.close_trade(trade,1.0,-40,'test-loss')
    allowed,reason=RiskManager(Settings(max_daily_loss_fraction=.03),ledger).approve()
    assert not allowed and 'дневного убытка' in reason

def test_calibration_requires_minimum_sample_and_wilson_bound(tmp_path):
    from auto_trader.performance import calibration_for_score
    ledger=Ledger(str(tmp_path/'calibration.db'),1000);empty=calibration_for_score(ledger,85,min_samples=30,min_win_rate_pct=55)
    assert empty['sample_size']==0 and not empty['calibrated_for_filtering']
    for _ in range(30):
        trade=ledger.open_trade('EURUSD','up',1,1.1,85);ledger.close_trade(trade,1.11,.01,'calibration-test')
    full=calibration_for_score(ledger,85,min_samples=30,min_win_rate_pct=55)
    assert full['sample_size']==30 and full['calibrated_for_filtering']

def test_settings_from_environment(monkeypatch):
    from auto_trader.config import settings_from_env
    monkeypatch.setenv('AUTO_TRADER_WATCHLIST','EURUSD, GBPUSD,EURUSD');monkeypatch.setenv('AUTO_TRADER_REQUIRE_CALIBRATED_EDGE','true');monkeypatch.setenv('AUTO_TRADER_STAKE_FRACTION','0.01')
    settings=settings_from_env()
    assert settings.watchlist==['EURUSD','GBPUSD'] and settings.require_calibrated_edge is True and settings.stake_fraction==pytest.approx(.01)

def test_kill_switch_persists_and_blocks_restart(tmp_path):
    path=str(tmp_path/'kill.db')
    ledger=Ledger(path,1000);engine=TradingEngine(Settings(),DemoMarketDataProvider(),ledger)
    result=asyncio.run(engine.activate_kill_switch())
    assert result['kill_switch_active'] is True
    second=TradingEngine(Settings(),DemoMarketDataProvider(),Ledger(path,1000))
    assert second.kill_switch_active is True
    with pytest.raises(ValueError):asyncio.run(second.start(1))
    second.reset_kill_switch()
    third=TradingEngine(Settings(),DemoMarketDataProvider(),Ledger(path,1000))
    assert third.kill_switch_active is False

def test_risk_cooldown_is_persisted(tmp_path):
    path=str(tmp_path/'cooldown.db');ledger=Ledger(path,1000)
    ledger.set_state('risk_cooldown_until','4102444800')
    ledger2=Ledger(path,1000)
    from auto_trader.risk import RiskManager
    manager=RiskManager(Settings(),ledger2)
    assert manager.cooldown_until==4102444800.0

def test_kill_switch_blocks_manual_scan(tmp_path):
    class MustNotFetch:
        name='TEST'
        async def get_snapshot(self,symbol):
            raise AssertionError('provider must not be called while kill switch is active')
    ledger=Ledger(str(tmp_path/'kill-scan.db'),1000)
    engine=TradingEngine(Settings(),MustNotFetch(),ledger)
    engine.kill_switch_active=True
    result=asyncio.run(engine.scan_once())
    assert result==[] and 'АВАРИЙНЫЙ СТОП' in engine.message
    assert ledger.positions()==[]

def test_kill_switch_closes_paper_position_using_fresh_quote(tmp_path):
    path=str(tmp_path/'kill-close.db');ledger=Ledger(path,1000)
    ledger.open_trade('EURUSD','up',10,1.1,80)
    engine=TradingEngine(Settings(),DemoMarketDataProvider(),ledger)
    engine.last_prices['EURUSD']={'bid':1.09,'ask':1.091,'observed_at':datetime.now(timezone.utc).timestamp()}
    result=asyncio.run(engine.activate_kill_switch())
    assert result['kill_switch_active'] is True
    assert ledger.positions()==[]
    assert ledger.trades(1)[0]['reason'].endswith('emergency-kill-switch')

def test_kill_switch_keeps_position_if_quote_is_stale(tmp_path):
    ledger=Ledger(str(tmp_path/'kill-stale.db'),1000)
    ledger.open_trade('EURUSD','up',10,1.1,80)
    engine=TradingEngine(Settings(),DemoMarketDataProvider(),ledger)
    engine.last_prices['EURUSD']={'bid':1.09,'ask':1.091,'observed_at':0}
    result=asyncio.run(engine.activate_kill_switch())
    assert result['kill_switch_active'] is True
    assert [p.symbol for p in ledger.positions()]==['EURUSD']
    assert 'Нет свежей котировки' in result['message']

def test_withdrawal_cannot_use_capital_reserved_by_open_position(tmp_path):
    ledger=Ledger(str(tmp_path/'reserved.db'),1000)
    ledger.open_trade('EURUSD','up',200,1.1)
    with pytest.raises(ValueError,match='зарезервирована'):
        ledger.cash_event('withdrawal',850,'must preserve open stake')
    assert ledger.balance()==1000 and ledger.reserved_capital()==200

def test_daily_risk_limit_includes_unrealized_loss(tmp_path):
    ledger=Ledger(str(tmp_path/'floating-risk.db'),1000)
    ledger.open_trade('EURUSD','up',100,1.1)
    engine=TradingEngine(Settings(max_daily_loss_fraction=.005),DemoMarketDataProvider(),ledger)
    engine.last_prices['EURUSD']={'bid':1.0,'ask':1.001,'observed_at':datetime.now(timezone.utc).timestamp()}
    allowed,reason=engine.risk.approve(engine.unrealized_pnl())
    assert not allowed and 'плавающего PnL' in reason

def test_paper_execution_applies_adverse_slippage_on_both_sides(tmp_path):
    from auto_trader.execution import PaperExecutionAdapter
    from auto_trader.models import Signal
    ledger=Ledger(str(tmp_path/'slippage.db'),1000)
    adapter=PaperExecutionAdapter(ledger,fee_bps=0,slippage_bps=10)
    signal=Signal(symbol='EURUSD',direction='up',score=80,confidence_label='test',eligible=True,reasons=[],gates=[],pattern_matches=[{'name':'bullish_engulfing'}],strategy_matches=[{'name':'trend_pullback'}],ensemble={'direction':'bullish'})
    snapshot=MarketSnapshot(symbol='EURUSD',candles=[],bid=1.0,ask=1.001,source='TEST')
    trade_id=adapter.open_position(signal,snapshot,100)
    position=ledger.positions()[0]
    assert position.entry_price>snapshot.ask
    adapter.close_position(position,1.001,'test')
    closed=ledger.trades(1)[0]
    assert closed['id']==trade_id and closed['exit']<1.001 and closed['pnl']<0
    details=__import__('json').loads(closed['signal_details'])
    assert details['patterns']==['bullish_engulfing'] and details['setups']==['trend_pullback']

def test_engine_respects_multiple_open_position_limit(tmp_path):
    from auto_trader.data import MarketDataProvider
    class MultiProvider(MarketDataProvider):
        name='TEST MULTI QUOTES'
        async def get_snapshot(self,symbol):
            rng=__import__('random').Random(5);now=datetime.now(timezone.utc).replace(second=0,microsecond=0);price=1.1;candles=[]
            for i in range(120):
                delta=.000012+rng.gauss(0,.00004)+math.sin(i*.55)*.000015;op=price;close=price+delta;wick=.00001
                candles.append(Candle(timestamp=now-timedelta(minutes=119-i),open=op,high=max(op,close)+wick,low=min(op,close)-wick,close=close,volume=100));price=close
            return MarketSnapshot(symbol=symbol,candles=candles,bid=price-.000001,ask=price+.000001,observed_at=datetime.now(timezone.utc),source=self.name)
    settings=Settings(watchlist=['EURUSD','GBPUSD'],max_open_positions=2)
    ledger=Ledger(str(tmp_path/'multi.db'),1000);engine=TradingEngine(settings,MultiProvider(),ledger)
    asyncio.run(engine.scan_once())
    assert {p.symbol for p in ledger.positions()}=={'EURUSD','GBPUSD'}

def test_total_exposure_cap_limits_additional_position_size(tmp_path):
    ledger=Ledger(str(tmp_path/'exposure.db'),1000)
    ledger.open_trade('EURUSD','up',10,1.1)
    risk=RiskManager(Settings(stake_fraction=.01,max_total_exposure_fraction=.015),ledger)
    assert risk.stake()==pytest.approx(5)

def test_ledger_migrates_legacy_trade_table(tmp_path):
    import sqlite3
    path=str(tmp_path/'legacy.db')
    db=sqlite3.connect(path)
    db.execute("CREATE TABLE trades(id INTEGER PRIMARY KEY AUTOINCREMENT,symbol TEXT NOT NULL,direction TEXT NOT NULL,stake REAL NOT NULL,entry REAL NOT NULL,opened TEXT NOT NULL,status TEXT NOT NULL)")
    db.commit();db.close()
    ledger=Ledger(path,1000)
    trade_id=ledger.open_trade('EURUSD','up',5,1.1,77,'migrated schema')
    trade=ledger.trades(1)[0]
    assert trade['id']==trade_id and trade['mode']=='paper' and trade['score']==77

def test_csv_provider_rejects_path_traversal_symbol(tmp_path):
    from auto_trader.data import CsvMarketDataProvider
    with pytest.raises(ValueError,match='Invalid market symbol'):
        asyncio.run(CsvMarketDataProvider(str(tmp_path)).get_snapshot('../secret'))

def test_engine_rejects_zero_session_duration(tmp_path):
    engine=TradingEngine(Settings(),DemoMarketDataProvider(),Ledger(str(tmp_path/'zero-session.db'),1000))
    with pytest.raises(ValueError,match='Длительность сессии'):
        asyncio.run(engine.start(0))

def test_stale_position_quote_uses_conservative_stop_loss_mark(tmp_path):
    ledger=Ledger(str(tmp_path/'stale-mark.db'),1000)
    ledger.open_trade('EURUSD','up',100,1.1)
    engine=TradingEngine(Settings(paper_stop_loss_pct=.25,estimated_fee_bps=1),DemoMarketDataProvider(),ledger)
    engine.last_prices['EURUSD']={'bid':1.099,'ask':1.1,'observed_at':0}
    assert engine.unrealized_pnl()==pytest.approx(-.27)

def test_performance_report_groups_observed_results_by_pattern_and_setup(tmp_path):
    from auto_trader.performance import performance_report
    ledger=Ledger(str(tmp_path/'pattern-stats.db'),1000)
    first=ledger.open_trade('EURUSD','up',10,1.1,80,'test',{'patterns':['bullish_engulfing'],'setups':['trend_pullback']})
    second=ledger.open_trade('EURUSD','up',10,1.1,80,'test',{'patterns':['bullish_engulfing'],'setups':['momentum_continuation']})
    ledger.close_trade(first,1.11,1,'test-win')
    ledger.close_trade(second,1.09,-1,'test-loss')
    report=performance_report(ledger)
    pattern=next(x for x in report['patterns'] if x['name']=='bullish_engulfing')
    assert pattern['trades']==2 and pattern['observed_win_rate_pct']==50
    assert len(report['wilson_95_pct'])==2 and len(pattern['wilson_95_pct'])==2
    assert {x['name'] for x in report['setups']}=={'trend_pullback','momentum_continuation'}

def test_execution_stress_test_compares_three_cost_regimes():
    now=datetime(2024,1,1,tzinfo=timezone.utc);candles=[];price=1.1
    for i in range(500):
        drift=.000015 if (i//80)%2==0 else -.000015;op=price;close=price+drift+math.sin(i*.7)*.00008
        candles.append(Candle(timestamp=now+timedelta(minutes=i),open=op,high=max(op,close)+.00003,low=min(op,close)-.00003,close=close,volume=100));price=close
    report=Backtester(Settings()).stress_test('TEST',candles)
    scenarios=report['scenarios']
    assert [s['scenario'] for s in scenarios]==['base','moderate_costs','severe_costs']
    assert scenarios[0]['spread_bps']<scenarios[1]['spread_bps']<scenarios[2]['spread_bps']
    assert scenarios[0]['slippage_bps']<scenarios[1]['slippage_bps']<scenarios[2]['slippage_bps']


def test_market_data_validation_rejects_duplicate_timestamps():
    from auto_trader.data import _validate_candles
    now=datetime(2024,1,1,tzinfo=timezone.utc)
    candles=[Candle(timestamp=now+timedelta(minutes=i),open=1.0,high=1.1,low=.9,close=1.0) for i in range(3)]
    candles[2].timestamp=candles[1].timestamp
    with pytest.raises(ValueError,match='duplicate or out-of-order'):
        _validate_candles(candles,'TEST')

def test_market_data_validation_rejects_impossible_ohlc():
    from auto_trader.data import _validate_candles
    now=datetime(2024,1,1,tzinfo=timezone.utc)
    candles=[Candle(timestamp=now+timedelta(minutes=i),open=1.0,high=1.1,low=.9,close=1.0) for i in range(2)]
    candles[1].high=.95
    with pytest.raises(ValueError,match='invalid OHLC'):
        _validate_candles(candles,'TEST')


def test_engine_blocks_stale_snapshot_before_signal_or_entry(tmp_path):
    from auto_trader.data import MarketDataProvider
    class StaleProvider(MarketDataProvider):
        name='TEST STALE'
        async def get_snapshot(self,symbol):
            snap=await DemoMarketDataProvider().get_snapshot(symbol)
            snap.observed_at=datetime.now(timezone.utc)-timedelta(seconds=1000)
            return snap
    ledger=Ledger(str(tmp_path/'stale-feed.db'),1000)
    engine=TradingEngine(Settings(max_data_age_seconds=30),StaleProvider(),ledger)
    result=asyncio.run(engine.scan_once())
    assert result==[] and ledger.positions()==[]
    assert 'Устаревшая котировка' in engine.message

def test_engine_blocks_abnormal_spread_before_entry(tmp_path):
    from auto_trader.data import MarketDataProvider
    class WideSpreadProvider(MarketDataProvider):
        name='TEST WIDE SPREAD'
        async def get_snapshot(self,symbol):
            snap=await DemoMarketDataProvider().get_snapshot(symbol)
            mid=(snap.ask+snap.bid)/2
            snap.bid=mid*.999
            snap.ask=mid*1.001
            snap.observed_at=datetime.now(timezone.utc)
            return snap
    ledger=Ledger(str(tmp_path/'wide-spread.db'),1000)
    engine=TradingEngine(Settings(max_spread_bps=5),WideSpreadProvider(),ledger)
    result=asyncio.run(engine.scan_once())
    assert result==[] and ledger.positions()==[]
    assert 'Аномальный спред' in engine.message
