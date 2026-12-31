"""Deterministic OHLC candlestick pattern detectors.

Detections are descriptive technical features, not probabilities or trade instructions.
Only completed candles supplied by the caller are inspected.
"""
from dataclasses import dataclass
from typing import Callable
from .models import Candle

@dataclass(frozen=True)
class PatternMatch:
    name: str
    direction: str
    candles_required: int
    strength: float
    context_tags: tuple[str, ...]
    description: str

def _parts(c):
    span=max(c.high-c.low,1e-12); body=abs(c.close-c.open)
    return span,body,c.high-max(c.open,c.close),min(c.open,c.close)-c.low

def _bull(c): return c.close>c.open
def _bear(c): return c.close<c.open
def _body_ratio(c):
    s,b,_,_=_parts(c); return b/s
def _near(a,b,tol): return abs(a-b)<=tol
def _doji(c): return _body_ratio(c)<=.10

def _hammer(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return l>=2*max(b,s*.04) and u<=s*.18 and b/s<=.38
def _inverted(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return u>=2*max(b,s*.04) and l<=s*.18 and b/s<=.38
def _pin_bull(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return l>=2.5*max(b,s*.03) and l/s>=.55 and c.close>=c.low+s*.55
def _pin_bear(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return u>=2.5*max(b,s*.03) and u/s>=.55 and c.close<=c.low+s*.45
def _prior_down(cs): return len(cs)>=5 and cs[-5].close>cs[-2].close
def _prior_up(cs): return len(cs)>=5 and cs[-5].close<cs[-2].close
def _hammer_down(cs): return _prior_down(cs) and _hammer(cs)
def _inverted_down(cs): return _prior_down(cs) and _inverted(cs)
def _hammer_up(cs): return _prior_up(cs) and _hammer(cs)
def _inverted_up(cs): return _prior_up(cs) and _inverted(cs)
def _prior_down(cs): return len(cs)>=5 and cs[-5].close>cs[-2].close
def _prior_up(cs): return len(cs)>=5 and cs[-5].close<cs[-2].close
def _hammer_down(cs): return _prior_down(cs) and _hammer(cs)
def _inverted_down(cs): return _prior_down(cs) and _inverted(cs)
def _hammer_up(cs): return _prior_up(cs) and _hammer(cs)
def _inverted_up(cs): return _prior_up(cs) and _inverted(cs)
def _maru_bull(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return _bull(c) and b/s>=.88 and u/s<=.07 and l/s<=.07
def _maru_bear(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return _bear(c) and b/s>=.88 and u/s<=.07 and l/s<=.07
def _doji_any(cs): return _doji(cs[-1])
def _long_doji(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return _doji(c) and (u+l)/s>=.75 and min(u,l)/s>=.25
def _dragonfly(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return _doji(c) and l/s>=.65 and u/s<=.10
def _gravestone(cs):
    c=cs[-1]; s,b,u,l=_parts(c); return _doji(c) and u/s>=.65 and l/s<=.10

def _engulf_bull(cs):
    a,b=cs[-2:]; return _bear(a) and _bull(b) and b.open<=a.close and b.close>=a.open and _body_ratio(b)>_body_ratio(a)
def _engulf_bear(cs):
    a,b=cs[-2:]; return _bull(a) and _bear(b) and b.open>=a.close and b.close<=a.open and _body_ratio(b)>_body_ratio(a)
def _harami_bull(cs):
    a,b=cs[-2:]; return _bear(a) and _bull(b) and min(a.open,a.close)<min(b.open,b.close) and max(b.open,b.close)<max(a.open,a.close)
def _harami_bear(cs):
    a,b=cs[-2:]; return _bull(a) and _bear(b) and min(b.open,b.close)>min(a.open,a.close) and max(b.open,b.close)<max(a.open,a.close)
def _piercing(cs):
    a,b=cs[-2:]; mid=(a.open+a.close)/2; return _bear(a) and _bull(b) and b.open<a.low and b.close>mid and b.close<a.open
def _dark_cloud(cs):
    a,b=cs[-2:]; mid=(a.open+a.close)/2; return _bull(a) and _bear(b) and b.open>a.high and b.close<mid and b.close>a.open
def _tweezer_bottom(cs):
    a,b=cs[-2:]; tol=max((a.high-a.low)*.08,abs(a.low)*1e-5); return _bear(a) and _bull(b) and _near(a.low,b.low,tol)
def _tweezer_top(cs):
    a,b=cs[-2:]; tol=max((a.high-a.low)*.08,abs(a.high)*1e-5); return _bull(a) and _bear(b) and _near(a.high,b.high,tol)
def _inside(cs):
    a,b=cs[-2:]; return b.high<a.high and b.low>a.low
def _morning(cs):
    a,b,c=cs[-3:]; return _bear(a) and _body_ratio(a)>.45 and _body_ratio(b)<.25 and _bull(c) and c.close>(a.open+a.close)/2
def _evening(cs):
    a,b,c=cs[-3:]; return _bull(a) and _body_ratio(a)>.45 and _body_ratio(b)<.25 and _bear(c) and c.close<(a.open+a.close)/2
def _soldiers(cs):
    a,b,c=cs[-3:]; return all(_bull(x) and _body_ratio(x)>.45 for x in (a,b,c)) and a.close<b.close<c.close and b.open<a.close and c.open<b.close
def _crows(cs):
    a,b,c=cs[-3:]; return all(_bear(x) and _body_ratio(x)>.45 for x in (a,b,c)) and a.close>b.close>c.close and b.open>a.close and c.open>b.close
def _rising_three(cs):
    a,b,c,d,e=cs[-5:]; return _bull(a) and _body_ratio(a)>.55 and all(x.high<a.high and x.low>a.low for x in (b,c,d)) and _bull(e) and e.close>a.close
def _falling_three(cs):
    a,b,c,d,e=cs[-5:]; return _bear(a) and _body_ratio(a)>.55 and all(x.high<a.high and x.low>a.low for x in (b,c,d)) and _bear(e) and e.close<a.close
def _break_bull(cs): return _bull(cs[-1]) and cs[-1].close>max(x.high for x in cs[-6:-1])
def _break_bear(cs): return _bear(cs[-1]) and cs[-1].close<min(x.low for x in cs[-6:-1])

PATTERN_DETECTORS = {
    "bullish_engulfing":("bullish",2,_engulf_bull,("reversal","two-candle"),"Bullish body engulfs prior bearish body."),
    "bearish_engulfing":("bearish",2,_engulf_bear,("reversal","two-candle"),"Bearish body engulfs prior bullish body."),
    "hammer":("bullish",5,_hammer_down,("potential-reversal","lower-wick"),"Long lower wick; requires prior downtrend context."),
    "inverted_hammer":("bullish",5,_inverted_down,("potential-reversal","upper-wick"),"Long upper wick; requires confirmation."),
    "hanging_man":("bearish",5,_hammer_up,("potential-reversal","lower-wick"),"Hammer-like shape after an advance."),
    "shooting_star":("bearish",5,_inverted_up,("potential-reversal","upper-wick"),"Long upper wick after an advance."),
    "bullish_pin_bar":("bullish",1,_pin_bull,("rejection","lower-wick"),"Strong lower-wick rejection."),
    "bearish_pin_bar":("bearish",1,_pin_bear,("rejection","upper-wick"),"Strong upper-wick rejection."),
    "morning_star":("bullish",3,_morning,("reversal","three-candle"),"Bearish impulse, small middle candle, bullish recovery."),
    "evening_star":("bearish",3,_evening,("reversal","three-candle"),"Bullish impulse, small middle candle, bearish recovery."),
    "three_white_soldiers":("bullish",3,_soldiers,("continuation","three-candle"),"Three strong rising bullish candles."),
    "three_black_crows":("bearish",3,_crows,("continuation","three-candle"),"Three strong falling bearish candles."),
    "rising_three_methods":("bullish",5,_rising_three,("continuation","five-candle"),"Bullish impulse, contained pause, bullish breakout."),
    "falling_three_methods":("bearish",5,_falling_three,("continuation","five-candle"),"Bearish impulse, contained pause, bearish breakdown."),
    "inside_bar":("neutral",2,_inside,("compression","breakout-watch"),"Latest candle is inside prior range."),
    "bullish_marubozu":("bullish",1,_maru_bull,("momentum","strong-body"),"Large bullish body with minimal wicks."),
    "bearish_marubozu":("bearish",1,_maru_bear,("momentum","strong-body"),"Large bearish body with minimal wicks."),
    "doji":("neutral",1,_doji_any,("indecision",),"Open and close are nearly equal."),
    "long_legged_doji":("neutral",1,_long_doji,("indecision","high-wicks"),"Doji with long upper and lower shadows."),
    "dragonfly_doji":("bullish",1,_dragonfly,("potential-reversal","lower-rejection"),"Doji with dominant lower shadow."),
    "gravestone_doji":("bearish",1,_gravestone,("potential-reversal","upper-rejection"),"Doji with dominant upper shadow."),
    "bullish_harami":("bullish",2,_harami_bull,("reversal","two-candle"),"Small bullish body inside prior bearish body."),
    "bearish_harami":("bearish",2,_harami_bear,("reversal","two-candle"),"Small bearish body inside prior bullish body."),
    "piercing_line":("bullish",2,_piercing,("reversal","two-candle"),"Bullish close recovers above prior-body midpoint."),
    "dark_cloud_cover":("bearish",2,_dark_cloud,("reversal","two-candle"),"Bearish close falls below prior-body midpoint."),
    "tweezer_bottom":("bullish",2,_tweezer_bottom,("reversal","equal-lows"),"Two candles reject a similar low."),
    "tweezer_top":("bearish",2,_tweezer_top,("reversal","equal-highs"),"Two candles reject a similar high."),
    "bullish_breakout":("bullish",6,_break_bull,("breakout","range-expansion"),"Close breaks above prior five-candle range."),
    "bearish_breakdown":("bearish",6,_break_bear,("breakdown","range-expansion"),"Close breaks below prior five-candle range."),
}

def detect_patterns(candles: list[Candle]) -> list[PatternMatch]:
    """Return deterministic matches; strength is a coarse heuristic tier, not probability or measured morphology."""
    found=[]
    for name,(direction,required,detector,tags,description) in PATTERN_DETECTORS.items():
        if len(candles)>=required and detector(candles):
            found.append(PatternMatch(name,direction,required,75.0 if required>=3 else 65.0,tags,description))
    return found
