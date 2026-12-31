from datetime import datetime, timedelta, timezone
from auto_trader.models import Candle
from auto_trader.patterns import PATTERN_DETECTORS, detect_patterns

def candle(o,h,l,c,i=0):
    return Candle(timestamp=datetime(2024,1,1,tzinfo=timezone.utc)+timedelta(minutes=i),open=o,high=h,low=l,close=c,volume=100)

def test_library_has_at_least_25_patterns():
    assert len(PATTERN_DETECTORS)>=25

def test_engulfing_patterns_are_deterministic():
    bull=[candle(10,11,8,9,0),candle(8.8,11.2,8.5,10.8,1)]
    bear=[candle(9,11,8.8,10.8,0),candle(11,11.2,8.5,8.7,1)]
    assert 'bullish_engulfing' in {x.name for x in detect_patterns(bull)}
    assert 'bearish_engulfing' in {x.name for x in detect_patterns(bear)}

def test_hammer_and_shooting_star_require_trend_context():
    down=[candle(15-i*.8,15.1-i*.8,14.2-i*.8,14.5-i*.8,i) for i in range(4)]
    up=[candle(10+i*.8,10.8+i*.8,9.9+i*.8,10.5+i*.8,i) for i in range(4)]
    hammer=down+[candle(11.8,12,9.8,11.9,4)]
    star=up+[candle(13.2,15.2,13.1,13.3,4)]
    assert 'hammer' in {x.name for x in detect_patterns(hammer)}
    assert 'shooting_star' in {x.name for x in detect_patterns(star)}
    assert 'hammer' not in {x.name for x in detect_patterns(up+[hammer[-1]])}

def test_three_candle_star_patterns():
    morning=[candle(12,12.2,9.8,10,0),candle(10,10.2,9.8,9.95,1),candle(9.9,11.5,9.8,11.3,2)]
    evening=[candle(10,12.2,9.8,12,0),candle(12,12.2,11.8,12.05,1),candle(12.1,12.2,10.5,10.7,2)]
    assert 'morning_star' in {x.name for x in detect_patterns(morning)}
    assert 'evening_star' in {x.name for x in detect_patterns(evening)}

def test_strength_is_not_probability():
    found=detect_patterns([candle(10,11,8,9),candle(8.8,11.2,8.5,10.8,1)])
    m=next(x for x in found if x.name=='bullish_engulfing')
    assert 0<m.strength<=100 and 'reversal' in m.context_tags
    assert 'probability' not in m.description.lower()


def test_setup_ensemble_is_not_a_probability():
    from auto_trader.setups import SetupMatch, ensemble_score
    report=ensemble_score([SetupMatch('momentum_continuation','bullish',72,('momentum',),'fixture')])
    assert report['direction']=='bullish' and report['bullish_score']==72
    assert 'not win probability' in report['label']
