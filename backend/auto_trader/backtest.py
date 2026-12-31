"""Leakage-aware, next-bar paper backtest. Results are historical research, not forecasts."""
from datetime import timedelta,timezone
from .config import Settings
from .models import Candle,MarketSnapshot,BacktestTrade,BacktestResult
from .strategy import SixLevelAnalyzer

class Backtester:
    def __init__(self,settings:Settings):self.settings=settings;self.analyzer=SixLevelAnalyzer(settings)
    def run(self,symbol:str,candles:list[Candle],start_balance:float=1000.0,spread_bps:float|None=None,fee_bps:float|None=None,expiry_bars:int=5,warmup:int=60)->BacktestResult:
        if len(candles)<warmup+expiry_bars+5:raise ValueError("Недостаточно свечей для бэктеста")
        if expiry_bars<1:raise ValueError("expiry_bars должен быть >= 1")
        if any(a.timestamp>=b.timestamp for a,b in zip(candles,candles[1:])):raise ValueError("Свечи должны идти строго по времени")
        spread=self.settings.max_spread_bps/2 if spread_bps is None else max(0,spread_bps)/2;fee=self.settings.estimated_fee_bps if fee_bps is None else max(0,fee_bps);slip=self.settings.estimated_slippage_bps
        balance=start_balance;peak=balance;max_dd=0.0;trades=[];i=warmup;current_day=None;day_start_balance=balance;daily_pnl=0.0;consecutive_losses=0;cooldown_until=None
        while i<len(candles)-expiry_bars-1:
            current_time=candles[i].timestamp;day=current_time.astimezone(timezone.utc).date()
            if day!=current_day:current_day=day;day_start_balance=balance;daily_pnl=0.0
            if daily_pnl<=-day_start_balance*self.settings.max_daily_loss_fraction:i+=1;continue
            if consecutive_losses>=self.settings.max_consecutive_losses:
                if cooldown_until is None:cooldown_until=current_time.timestamp()+self.settings.cooldown_after_loss_seconds
                if current_time.timestamp()<cooldown_until:i+=1;continue
                consecutive_losses=0;cooldown_until=None
            history=candles[:i+1];last=history[-1]
            snap=MarketSnapshot(symbol=symbol,candles=history,bid=last.close*(1-spread/10000),ask=last.close*(1+spread/10000),observed_at=last.timestamp+timedelta(seconds=self.settings.max_data_age_seconds/2),source="HISTORICAL CSV")
            sig=self.analyzer.analyze(snap)
            if not sig.eligible:i+=1;continue
            entry_bar=candles[i+1];entry=entry_bar.open*(1+(spread+slip)/10000 if sig.direction=="up" else 1-(spread+slip)/10000)
            stop=entry*(1-self.settings.paper_stop_loss_pct/100 if sig.direction=="up" else 1+self.settings.paper_stop_loss_pct/100);target=entry*(1+self.settings.paper_take_profit_pct/100 if sig.direction=="up" else 1-self.settings.paper_take_profit_pct/100)
            exit_bar=candles[i+1+expiry_bars];exitp=None;exit_reason="expiry"
            for bar in candles[i+1:i+2+expiry_bars]:
                if sig.direction=="up":
                    if bar.low*(1-spread/10000)<=stop:exitp=stop;exit_bar=bar;exit_reason="stop-loss";break
                    if bar.high*(1-spread/10000)>=target:exitp=target;exit_bar=bar;exit_reason="take-profit";break
                else:
                    if bar.high*(1+spread/10000)>=stop:exitp=stop;exit_bar=bar;exit_reason="stop-loss";break
                    if bar.low*(1+spread/10000)<=target:exitp=target;exit_bar=bar;exit_reason="take-profit";break
            if exitp is None:exitp=exit_bar.close*(1-(spread+slip)/10000 if sig.direction=="up" else 1+(spread+slip)/10000)
            else:exitp=exitp*(1-slip/10000 if sig.direction=="up" else 1+slip/10000)
            gross=((exitp/entry)-1)*100*(1 if sig.direction=="up" else -1);net=gross-2*fee/100;stake=balance*self.settings.stake_fraction;pnl=stake*net/100
            exit_day=exit_bar.timestamp.astimezone(timezone.utc).date()
            if exit_day!=current_day:current_day=exit_day;day_start_balance=balance;daily_pnl=0.0
            balance+=pnl;daily_pnl+=pnl
            if pnl<0:consecutive_losses+=1
            else:consecutive_losses=0;cooldown_until=None
            peak=max(peak,balance);dd=(peak-balance)/peak*100 if peak else 0;max_dd=max(max_dd,dd)
            trades.append(BacktestTrade(symbol=symbol,direction=sig.direction,entry_time=entry_bar.timestamp,exit_time=exit_bar.timestamp,entry_price=entry,exit_price=exitp,gross_return_pct=gross,net_return_pct=net,pnl=pnl,signal_score=sig.score,exit_reason=exit_reason))
            i+=expiry_bars+1
        wins=sum(t.pnl>0 for t in trades);losses=sum(t.pnl<0 for t in trades);gp=sum(t.pnl for t in trades if t.pnl>0);gl=abs(sum(t.pnl for t in trades if t.pnl<0));pf=gp/gl if gl else None;total_ret=(balance/start_balance-1)*100 if start_balance else 0
        warnings=["Исторический тест не гарантирует будущую доходность.","Параметры стратегии не оптимизированы на независимой выборке.","Результат зависит от качества исходных свечей и предположений об исполнении."]
        if len(trades)<30:warnings.append("Менее 30 сделок: статистическая оценка крайне ненадёжна.")
        return BacktestResult(symbol=symbol,trades=len(trades),wins=wins,losses=losses,win_rate_pct=(wins/len(trades)*100 if trades else 0),net_return_pct=total_ret,profit_factor=pf,max_drawdown_pct=max_dd,expectancy_per_trade=(sum(t.pnl for t in trades)/len(trades) if trades else 0),start_balance=start_balance,end_balance=balance,warnings=warnings,trade_log=trades[:1000])

    def stress_test(self,symbol:str,candles:list[Candle],start_balance:float=1000.0,expiry_bars:int=5,warmup:int=60):
        base_spread=self.settings.max_spread_bps
        base_fee=self.settings.estimated_fee_bps
        base_slippage=self.settings.estimated_slippage_bps
        scenarios=[('base',base_spread,base_fee,base_slippage),('moderate_costs',base_spread*1.5,base_fee*1.25,base_slippage*2),('severe_costs',base_spread*2.5,base_fee*1.5,base_slippage*5)]
        reports=[]
        for name,spread,fee,slippage in scenarios:
            scenario_settings=self.settings.model_copy(update={'estimated_slippage_bps':slippage})
            result=Backtester(scenario_settings).run(symbol,candles,start_balance,spread,fee,expiry_bars,warmup)
            reports.append({'scenario':name,'spread_bps':spread,'fee_bps':fee,'slippage_bps':slippage,'trades':result.trades,'win_rate_pct':result.win_rate_pct,'net_return_pct':result.net_return_pct,'profit_factor':result.profit_factor,'max_drawdown_pct':result.max_drawdown_pct,'expectancy_per_trade':result.expectancy_per_trade,'warnings':result.warnings})
        return {'symbol':symbol,'method':'same chronological candles and signals; only execution costs are stressed','scenarios':reports,'warning':'Stress scenarios are sensitivity checks, not forecasts or probability estimates.'}
