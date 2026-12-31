from .indicators import series, trend_direction, rsi, volatility_pct, candle_quality, atr_pct, ema
from .models import MarketSnapshot, Signal, GateResult
from .config import Settings
from .patterns import detect_patterns
from .setups import evaluate_setups, ensemble_score

class SixLevelAnalyzer:
    """Strict six-gate ranking engine. Score is NOT a win probability."""
    def __init__(self, settings: Settings): self.settings=settings

    def analyze(self, snap: MarketSnapshot) -> Signal:
        c=snap.candles; closes=series(c); gates=[]; reasons=[]
        pattern_matches=[m.__dict__ for m in detect_patterns(c)]
        setup_matches=evaluate_setups(c)
        strategy_matches=[m.__dict__ for m in setup_matches]
        ensemble=ensemble_score(setup_matches)
        def gate(name, passed, score, detail): gates.append(GateResult(name=name,passed=bool(passed),score=float(max(0,min(100,score))),detail=detail))
        if len(c)<40:
            gate("1. Качество данных",False,0,"Нужно минимум 40 свечей")
            for n in ["2. Условия рынка","3. Тренд","4. Импульс","5. Свечная структура","6. Согласованность"]: gate(n,False,0,"Проверка невозможна без истории")
            return Signal(symbol=snap.symbol,direction="none",score=0,confidence_label="Нет оценки",eligible=False,reasons=["Недостаточно истории"],gates=gates,pattern_matches=pattern_matches,strategy_matches=strategy_matches,ensemble=ensemble)
        timestamps=[x.timestamp for x in c]
        age=(snap.observed_at-c[-1].timestamp).total_seconds()
        ordered=all(a<b for a,b in zip(timestamps,timestamps[1:]))
        valid_ohlc=all(x.low<=min(x.open,x.close)<=max(x.open,x.close)<=x.high for x in c)
        g1=ordered and valid_ohlc and 0<=age<=self.settings.max_data_age_seconds and snap.bid>0 and snap.ask>=snap.bid
        gate("1. Качество и свежесть данных",g1,100 if g1 else 0,f"Возраст {age:.0f} сек.; порядок/OHLC {'OK' if ordered and valid_ohlc else 'ошибка'}; {snap.source}")
        mid=(snap.bid+snap.ask)/2; spread=(snap.ask-snap.bid)/mid*10000
        vol=volatility_pct(closes); atr=atr_pct(c)
        g2=self.settings.min_volatility_pct<=vol<=self.settings.max_volatility_pct and spread<=self.settings.max_spread_bps
        gate("2. Условия и издержки рынка",g2,max(0,100-spread*5-vol*30) if g2 else max(0,60-spread*5-vol*30),f"Волатильность {vol:.5f}%; ATR {atr:.5f}%; спред {spread:.2f} б.п.")
        direction=trend_direction(closes); fast,slow=ema(closes,9),ema(closes,21)
        trend_strength=abs(fast-slow)/mid*10000
        g3=direction!="none"
        gate("3. Направление тренда",g3,min(100,65+trend_strength*2) if g3 else 0,f"EMA 9/21: {direction}; расхождение {trend_strength:.2f} б.п.")
        rv=rsi(closes)
        momentum=(direction=="up" and 48<=rv<=68) or (direction=="down" and 32<=rv<=52)
        gate("4. Импульс и RSI",momentum,80 if momentum else 15,f"RSI(14): {rv:.1f}")
        cq=candle_quality(c); last=c[-1]; candle_dir="up" if last.close>last.open else "down"
        candle_ok=direction==candle_dir and cq>=.50
        gate("5. Свечная структура",candle_ok,cq*100,f"Тело/закрытие: {cq*100:.0f}/100; направление: {candle_dir}; найдено паттернов: {len(pattern_matches)}")
        ret3=(closes.iloc[-1]/closes.iloc[-4]-1)*100 if len(closes)>=4 else 0
        micro_ok=(direction=="up" and ret3>0 and last.close>last.open) or (direction=="down" and ret3<0 and last.close<last.open)
        consensus=g3 and momentum and candle_ok and micro_ok
        gate("6. Согласованность стратегий",consensus,90 if consensus else 0,f"Тренд + импульс + свеча + 3-свечный импульс {'согласованы' if consensus else 'не согласованы'}")
        score=round(sum(g.score for g in gates)/6,1)
        eligible=all(g.passed for g in gates) and score>=self.settings.min_signal_score
        for g in gates:
            if not g.passed: reasons.append(g.detail)
        if not reasons: reasons=["Все 6 фильтров пройдены; это кандидат для paper-теста, не прогноз вероятности"]
        return Signal(symbol=snap.symbol,direction=direction,score=score,confidence_label="Рейтинг фильтров (не вероятность выигрыша)",eligible=eligible,reasons=reasons,gates=gates,entry_reference=mid,pattern_matches=pattern_matches,strategy_matches=strategy_matches,ensemble=ensemble)
