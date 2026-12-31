from math import sqrt
import json
from .ledger import Ledger

def wilson_interval(wins:int,n:int,z:float=1.96):
    if n==0:return [0.0,0.0]
    p=wins/n; den=1+z*z/n; center=(p+z*z/(2*n))/den
    half=z*sqrt((p*(1-p)+z*z/(4*n))/n)/den
    return [max(0,(center-half)*100),min(100,(center+half)*100)]

def _tag_performance(trades,field):
    groups={}
    for trade in trades:
        try:metadata=json.loads(trade.get('signal_details') or '{}')
        except (TypeError,ValueError):metadata={}
        for tag in set(metadata.get(field,[]) or []):groups.setdefault(str(tag),[]).append(trade)
    report=[]
    for tag,group in sorted(groups.items()):
        wins=sum(t['pnl']>0 for t in group);n=len(group)
        report.append({'name':tag,'trades':n,'wins':wins,'losses':sum(t['pnl']<0 for t in group),'observed_win_rate_pct':wins/n*100 if n else None,'wilson_95_pct':wilson_interval(wins,n) if n else None,'reliable_sample':n>=30,'expectancy_per_trade':sum(t['pnl'] for t in group)/n if n else None})
    return report

def performance_report(ledger:Ledger):
    trades=[t for t in ledger.trades(1000) if t['status']=='closed']
    wins=sum(t['pnl']>0 for t in trades); losses=sum(t['pnl']<0 for t in trades)
    gp=sum(t['pnl'] for t in trades if t['pnl']>0); gl=abs(sum(t['pnl'] for t in trades if t['pnl']<0)); bands=[]
    for lo,hi in [(0,60),(60,70),(70,80),(80,90),(90,101)]:
        group=[t for t in trades if lo<=float(t['score'])<hi]; w=sum(t['pnl']>0 for t in group); n=len(group)
        bands.append({"score_band":f"{lo}-{hi if hi<101 else 100}","trades":n,"wins":w,"win_rate_pct":w/n*100 if n else None,"wilson_95_pct":wilson_interval(w,n) if n else None,"reliable_sample":n>=30})
    return {"closed_trades":len(trades),"wins":wins,"losses":losses,"win_rate_pct":wins/len(trades)*100 if trades else None,"wilson_95_pct":wilson_interval(wins,len(trades)) if trades else None,"profit_factor":gp/gl if gl else (None if not gp else "infinite"),"expectancy_per_trade":sum(t['pnl'] for t in trades)/len(trades) if trades else None,"score_bands":bands,"patterns":_tag_performance(trades,"patterns"),"setups":_tag_performance(trades,"setups"),"warning":"Observed closed paper-trade statistics, not a forecast. Groups with fewer than 30 trades are unreliable."}

def calibration_for_score(ledger:Ledger,score:float,min_samples:int=30,min_win_rate_pct:float=55.0):
    lo,hi=next(((a,b) for a,b in [(0,60),(60,70),(70,80),(80,90),(90,101)] if a<=score<b),(90,101))
    group=[t for t in ledger.trades(1000) if t['status']=='closed' and lo<=float(t['score'])<hi]
    wins=sum(t['pnl']>0 for t in group); n=len(group); rate=(wins/n*100) if n else None; interval=wilson_interval(wins,n) if n else None
    calibrated=n>=min_samples and interval is not None and interval[0]>=min_win_rate_pct
    return {"score_band":f"{lo}-{min(hi,100)}","sample_size":n,"observed_win_rate_pct":rate,"wilson_95_pct":interval,"calibrated_for_filtering":calibrated,"minimum_sample":min_samples,"minimum_wilson_lower_bound_pct":min_win_rate_pct}
