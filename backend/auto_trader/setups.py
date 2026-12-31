"""Independent deterministic market setups and transparent ensemble score.

Scores are heuristic evidence rankings, never probabilities. This module does not
place orders and is intentionally not wired as an automatic entry override.
"""
from dataclasses import dataclass
from .models import Candle
from .patterns import detect_patterns

@dataclass(frozen=True)
class SetupMatch:
    name: str
    direction: str
    score: float
    context_tags: tuple[str, ...]
    rationale: str

def _ema(values, period):
    alpha=2/(period+1); result=values[0]
    for value in values[1:]: result=alpha*value+(1-alpha)*result
    return result

def _range(candles):
    return max(x.high for x in candles), min(x.low for x in candles)

def evaluate_setups(candles: list[Candle]) -> list[SetupMatch]:
    if len(candles)<30: return []
    c=candles; closes=[x.close for x in c]; last=c[-1]; prev=c[-2]
    e9=_ema(closes[-40:],9); e21=_ema(closes[-60:],21)
    matches=[]
    if e9>e21 and last.low<=e9*1.001 and last.close>e9 and last.close>last.open:
        matches.append(SetupMatch("trend_pullback","bullish",76,("trend","pullback"),"Uptrend with bullish close back above EMA9."))
    if e9<e21 and last.high>=e9*.999 and last.close<e9 and last.close<last.open:
        matches.append(SetupMatch("trend_pullback","bearish",76,("trend","pullback"),"Downtrend with bearish close back below EMA9."))
    prior=c[-22:-2]; level_hi=max(x.high for x in prior); level_lo=min(x.low for x in prior)
    if prev.close>level_hi and last.low<=level_hi*1.002 and last.close>level_hi:
        matches.append(SetupMatch("breakout_retest","bullish",82,("breakout","retest"),"Prior upside break followed by successful level retest."))
    if prev.close<level_lo and last.high>=level_lo*.998 and last.close<level_lo:
        matches.append(SetupMatch("breakout_retest","bearish",82,("breakdown","retest"),"Prior downside break followed by failed reclaim."))
    hi,lo=_range(c[-21:-1]); width=max(hi-lo,1e-12); span=max(last.high-last.low,1e-12)
    if abs(e9-e21)/max(last.close,1e-12)<.0015:
        if last.low<=lo+width*.12 and (min(last.open,last.close)-last.low)/span>.45 and last.close>last.open:
            matches.append(SetupMatch("range_rejection","bullish",70,("range","support-rejection"),"Bullish rejection near recent range low."))
        if last.high>=hi-width*.12 and (last.high-max(last.open,last.close))/span>.45 and last.close<last.open:
            matches.append(SetupMatch("range_rejection","bearish",70,("range","resistance-rejection"),"Bearish rejection near recent range high."))
    trio=c[-3:]
    if all(x.close>x.open for x in trio) and trio[0].close<trio[1].close<trio[2].close:
        matches.append(SetupMatch("momentum_continuation","bullish",72,("momentum","continuation"),"Three rising bullish closes."))
    if all(x.close<x.open for x in trio) and trio[0].close>trio[1].close>trio[2].close:
        matches.append(SetupMatch("momentum_continuation","bearish",72,("momentum","continuation"),"Three falling bearish closes."))
    patterns={x.name for x in detect_patterns(c)}; drift=closes[-4]-closes[-10]
    if "bullish_engulfing" in patterns and drift<0:
        matches.append(SetupMatch("reversal_confirmation","bullish",78,("reversal","confirmed-engulfing"),"Bullish engulfing after short-term decline."))
    if "bearish_engulfing" in patterns and drift>0:
        matches.append(SetupMatch("reversal_confirmation","bearish",78,("reversal","confirmed-engulfing"),"Bearish engulfing after short-term advance."))
    return matches

def ensemble_score(matches: list[SetupMatch]) -> dict:
    totals={"bullish":0.0,"bearish":0.0}; counts={"bullish":0,"bearish":0}
    for match in matches:
        if match.direction in totals:
            totals[match.direction]+=match.score; counts[match.direction]+=1
    averages={k:(totals[k]/counts[k] if counts[k] else 0.0) for k in totals}
    if counts["bullish"]==counts["bearish"]==0: direction="none"
    elif averages["bullish"]==averages["bearish"]: direction="mixed"
    else: direction=max(averages,key=averages.get)
    return {"direction":direction,"bullish_score":round(averages["bullish"],1),"bearish_score":round(averages["bearish"],1),"bullish_setups":counts["bullish"],"bearish_setups":counts["bearish"],"label":"heuristic evidence score, not win probability"}
