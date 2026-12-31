from datetime import datetime,timedelta,timezone
from auto_trader.models import Candle
from auto_trader.setups import evaluate_setups,ensemble_score

def c(o,h,l,cl,i):
    return Candle(timestamp=datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(minutes=i),open=o,high=h,low=l,close=cl,volume=100)

def names(candles):
    return {m.name for m in evaluate_setups(candles)}

def test_trend_pullback_setup():
    candles=[c(100+i*.1-.02,100+i*.1+.1,100+i*.1-.1,100+i*.1,i) for i in range(39)]
    candles.append(c(103.3,103.7,103.2,103.6,39))
    assert 'trend_pullback' in names(candles)

def test_breakout_retest_setup():
    candles=[c(100,101,99,100,i) for i in range(30)]
    candles.extend([c(100,102.5,99.9,102,30),c(101.1,101.7,100.9,101.5,31)])
    assert 'breakout_retest' in names(candles)

def test_range_rejection_setup():
    candles=[c(100,101,99,100,i) for i in range(30)]
    candles.append(c(99.7,100.2,99,100.1,30))
    assert 'range_rejection' in names(candles)

def test_momentum_continuation_setup():
    candles=[c(100,101,99,100,i) for i in range(30)]
    candles.extend([c(100,100.4,99.9,100.3,30),c(100.3,100.7,100.2,100.6,31),c(100.6,101,100.5,100.9,32)])
    assert 'momentum_continuation' in names(candles)

def test_reversal_confirmation_setup():
    candles=[c(130-i,130.2-i,128.8-i,129-i,i) for i in range(30)]
    candles.extend([c(101,101.2,99.8,100,10),c(99.8,101.5,99.5,101.3,11)])
    assert 'reversal_confirmation' in names(candles)

def test_setup_ensemble_keeps_directional_scores_separate():
    candles=[c(100,101,99,100,i) for i in range(30)]
    candles.extend([c(100,100.4,99.9,100.3,30),c(100.3,100.7,100.2,100.6,31),c(100.6,101,100.5,100.9,32)])
    report=ensemble_score(evaluate_setups(candles))
    assert report['direction']=='bullish'
    assert report['bullish_score']>0 and report['bearish_score']==0
    assert 'not win probability' in report['label']
