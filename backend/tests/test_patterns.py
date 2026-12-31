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

def test_all_registered_patterns_have_positive_synthetic_fixtures():
    down=[candle(15-i*.8,15.1-i*.8,14.2-i*.8,14.5-i*.8,i) for i in range(4)]
    up=[candle(10+i*.8,10.8+i*.8,9.9+i*.8,10.5+i*.8,i) for i in range(4)]
    fixtures={
        'bullish_engulfing':[candle(10,11,8,9,0),candle(8.8,11.2,8.5,10.8,1)],
        'bearish_engulfing':[candle(9,11,8.8,10.8,0),candle(11,11.2,8.5,8.7,1)],
        'hammer':down+[candle(11.8,12,9.8,11.9,4)],
        'inverted_hammer':down+[candle(11.8,14,11.7,11.9,4)],
        'hanging_man':up+[candle(13,13.2,10.8,13.1,4)],
        'shooting_star':up+[candle(13.2,15.2,13.1,13.3,4)],
        'bullish_pin_bar':[candle(10.5,10.6,8,10.5)],
        'bearish_pin_bar':[candle(10.1,12.5,10,10.1)],
        'morning_star':[candle(12,12.2,9.8,10,0),candle(9.9,10.1,9.7,9.95,1),candle(9.9,11.5,9.8,11.3,2)],
        'evening_star':[candle(10,12.2,9.8,12,0),candle(12,12.2,11.8,12.05,1),candle(12.1,12.2,10.5,10.7,2)],
        'three_white_soldiers':[candle(10,11.2,9.9,11.1,0),candle(11.05,12.2,11,12.1,1),candle(12.05,13.2,12,13.1,2)],
        'three_black_crows':[candle(13,13.1,11.9,12,0),candle(12.05,12.1,10.9,11,1),candle(11.05,11.1,9.9,10,2)],
        'rising_three_methods':[candle(10,12,9.8,11.8,0),candle(11.6,11.9,10.5,11.4,1),candle(11.5,11.8,10.7,11.2,2),candle(11.3,11.7,10.6,11.1,3),candle(11.2,12.5,11.1,12.4,4)],
        'falling_three_methods':[candle(12,12.2,10,10.2,0),candle(10.4,11.5,10.1,10.6,1),candle(10.5,11.3,10.2,10.8,2),candle(10.7,11.4,10.3,10.9,3),candle(10.8,10.9,9.5,9.6,4)],
        'inside_bar':[candle(10,12,9,11,0),candle(10.2,11.5,9.5,10.8,1)],
        'bullish_marubozu':[candle(10,11.01,10,11,0)],
        'bearish_marubozu':[candle(11,11,9.99,10,0)],
        'doji':[candle(10,11,9,10.05,0)],
        'long_legged_doji':[candle(10,12,8,10.02,0)],
        'dragonfly_doji':[candle(10,10.1,8,10.02,0)],
        'gravestone_doji':[candle(10,12,9.9,10.02,0)],
        'bullish_harami':[candle(12,12.2,9.8,10,0),candle(10.5,11.2,10.3,11,1)],
        'bearish_harami':[candle(10,12.2,9.8,12,0),candle(11.5,11.7,10.8,11,1)],
        'piercing_line':[candle(12,12.2,9.8,10,0),candle(9.7,11.3,9.6,11.2,1)],
        'dark_cloud_cover':[candle(10,12,9.8,12,0),candle(12.1,12.2,10.7,10.8,1)],
        'tweezer_bottom':[candle(11,11.2,9,9.5,0),candle(9.4,10.5,9.05,10.3,1)],
        'tweezer_top':[candle(9,11,8.8,10.8,0),candle(10.6,11.05,10.2,10.3,1)],
        'bullish_breakout':[candle(10,11,9.8,10.5,i) for i in range(5)]+[candle(10.5,12.2,10.4,12,5)],
        'bearish_breakdown':[candle(10,10.2,9,9.5,i) for i in range(5)]+[candle(9.5,9.6,7.8,8,5)],
    }
    missing=set(PATTERN_DETECTORS)-set(fixtures)
    assert not missing, f'Missing synthetic fixtures: {sorted(missing)}'
    for name,fixture in fixtures.items():
        matches={m.name for m in detect_patterns(fixture)}
        assert name in matches, f'{name} not detected; other matches: {sorted(matches)}'
