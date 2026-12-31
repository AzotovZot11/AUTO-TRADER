import asyncio
from datetime import datetime,timezone
from .config import Settings
from .data import MarketDataProvider,DemoMarketDataProvider
from .strategy import SixLevelAnalyzer
from .ledger import Ledger
from .risk import RiskManager
from .execution import PaperExecutionAdapter,ExecutionAdapter
from .performance import calibration_for_score

class TradingEngine:
    def __init__(self,settings=None,provider:MarketDataProvider|None=None,ledger:Ledger|None=None,execution:ExecutionAdapter|None=None):
        self.settings=settings or Settings();self.provider=provider or DemoMarketDataProvider();self.ledger=ledger or Ledger(initial_balance=self.settings.initial_balance)
        self.analyzer=SixLevelAnalyzer(self.settings);self.risk=RiskManager(self.settings,self.ledger);self.execution=execution or PaperExecutionAdapter(self.ledger,self.settings.estimated_fee_bps,self.settings.estimated_slippage_bps)
        self.running=False;self.kill_switch_active=self.ledger.get_state('kill_switch_active','false')=='true';self.last_signals=[];self.message="Ожидание запуска";self.started_at=None;self.session_deadline=None;self._task=None;self._lock=asyncio.Lock();self.last_prices={};self.last_source=self.provider.name
    async def scan_once(self):
        async with self._lock:
            if self.kill_switch_active:
                self.message='АВАРИЙНЫЙ СТОП АКТИВЕН: сканирование и новые входы заблокированы.'
                return []
            signals=[];snapshots={};data_rejections=[]
            for symbol in self.settings.watchlist:
                try:
                    snap=await self.provider.get_snapshot(symbol)
                    now=datetime.now(timezone.utc)
                    observed=snap.observed_at
                    if observed.tzinfo is None: raise ValueError("Время снимка не содержит часовой пояс")
                    age=(now-observed.astimezone(timezone.utc)).total_seconds()
                    if age < -5: raise ValueError(f"Время снимка из будущего ({age:.1f} сек.)")
                    if age > self.settings.max_data_age_seconds:
                        raise ValueError(f"Устаревшая котировка: возраст {age:.0f} сек., лимит {self.settings.max_data_age_seconds} сек.")
                    if snap.ask < snap.bid: raise ValueError("Некорректный рынок: ask ниже bid")
                    if snap.ask <= 0 or snap.bid <= 0: raise ValueError("Некорректная цена bid/ask")
                    mid=(snap.ask+snap.bid)/2
                    spread=(snap.ask-snap.bid)/mid*10000
                    if spread > self.settings.max_spread_bps:
                        raise ValueError(f"Аномальный спред {spread:.2f} б.п. (лимит {self.settings.max_spread_bps:.2f})")
                    snapshots[symbol]=snap
                    sig=self.analyzer.analyze(snap);signals.append(sig);self.ledger.record_signal(sig,snap.source)
                except Exception as exc:
                    reason=f"{symbol}: {type(exc).__name__}: {exc}"
                    data_rejections.append(reason)
                    self.message=f"Ошибка данных {reason}"
            self.last_signals=signals;self.last_prices={k:{"bid":v.bid,"ask":v.ask,"observed_at":v.observed_at.timestamp()} for k,v in snapshots.items()};self.last_source=self.provider.name
            await self._manage_positions(snapshots)
            candidates=sorted((s for s in signals if s.eligible),key=lambda s:s.score,reverse=True)
            open_symbols={p.symbol for p in self.ledger.positions()}
            for candidate in candidates:
                if len(self.ledger.positions())>=self.settings.max_open_positions:break
                if candidate.symbol in open_symbols:continue
                await self._consider_entry(candidate,snapshots[candidate.symbol])
                if any(p.symbol==candidate.symbol for p in self.ledger.positions()):open_symbols.add(candidate.symbol)
            if not self.ledger.positions() and not candidates:
                if data_rejections:
                    self.message="Входы заблокированы проверкой рыночных данных: "+"; ".join(data_rejections)
                else:
                    self.message="Сделок нет: ни один инструмент не прошёл все шесть уровней проверки."
            return signals
    def position_unrealized_pnl(self,position):
        quote=self.last_prices.get(position.symbol)
        fees=position.stake*(2*self.settings.estimated_fee_bps/10000)
        if not quote or datetime.now(timezone.utc).timestamp()-quote.get("observed_at",0)>self.settings.max_data_age_seconds:
            return -position.stake*self.settings.paper_stop_loss_pct/100-fees
        mark=quote['bid'] if position.direction=='up' else quote['ask']
        slip=self.settings.estimated_slippage_bps/10000
        mark=mark*(1-slip if position.direction=='up' else 1+slip)
        ret=(mark/position.entry_price-1)*(1 if position.direction=='up' else -1)
        return position.stake*ret-fees
    def unrealized_pnl(self):
        return sum(self.position_unrealized_pnl(position) for position in self.ledger.positions())
    async def _consider_entry(self,sig,snap):
        if len(self.ledger.positions())>=self.settings.max_open_positions:return
        calibration=calibration_for_score(self.ledger,sig.score,self.settings.min_calibration_samples,self.settings.min_calibrated_win_rate_pct)
        if self.settings.require_calibrated_edge and not calibration["calibrated_for_filtering"]:
            self.message=f"Сделок нет: score диапазон {calibration['score_band']} не подтверждён достаточной выборкой и доверительным интервалом.";return
        if snap.source.startswith("SYNTHETIC") and not self.settings.allow_synthetic_paper_trades:
            self.message=f"Сделок нет: {sig.symbol} ({sig.score:.1f}/100) не открыт — источник синтетический.";return
        ok,why=self.risk.approve(self.unrealized_pnl())
        if not ok:self.message=f"Сделок нет: вход заблокирован — {why}.";return
        stake=self.risk.stake()
        if stake<=0:self.message="Сделок нет: размер виртуальной позиции равен нулю.";return
        self.execution.open_position(sig,snap,stake);self.message=f"PAPER: открыта виртуальная позиция {sig.symbol} {sig.direction.upper()}, объём {stake:.2f}."
    async def _manage_positions(self,snapshots):
        now=datetime.now(timezone.utc)
        for p in self.ledger.positions():
            snap=snapshots.get(p.symbol)
            if snap is None:continue
            price=snap.bid if p.direction=="up" else snap.ask;ret=((price/p.entry_price)-1)*(1 if p.direction=="up" else -1)*100;age=(now-p.opened_at).total_seconds();reason=None
            if ret<=-self.settings.paper_stop_loss_pct:reason="stop-loss"
            elif ret>=self.settings.paper_take_profit_pct:reason="take-profit"
            elif age>=self.settings.paper_expiry_seconds:reason="expiry"
            if reason:self.execution.close_position(p,price,reason)
    async def start(self,session_hours:float|None=None):
        if self.kill_switch_active:raise ValueError('Аварийный стоп активен. Сначала выполните ручной сброс.')
        if self.running:return
        hours=self.settings.session_hours if session_hours is None else session_hours
        if not .1<=hours<=24:raise ValueError("Длительность сессии должна быть от 0.1 до 24 часов")
        self.running=True;self.started_at=datetime.now(timezone.utc);self.session_deadline=self.started_at.timestamp()+hours*3600;self.ledger.audit("SESSION_START",f"hours={hours}; provider={self.provider.name}");self.message=f"Мониторинг запущен на {hours:g} ч. PAPER MODE.";self._task=asyncio.create_task(self._loop())
    async def _loop(self):
        try:
            while self.running:
                if datetime.now(timezone.utc).timestamp()>=self.session_deadline:
                    self.running=False;self.message="Мониторинг автоматически остановлен: время сессии завершено.";self.ledger.audit("SESSION_AUTO_STOP",self.message);break
                await self.scan_once();await asyncio.sleep(self.settings.scan_interval_seconds)
        except asyncio.CancelledError:raise
        except Exception as exc:
            self.running=False;self.message=f"Критическая ошибка цикла: {type(exc).__name__}: {exc}";self.ledger.audit("ENGINE_ERROR",self.message)
    async def stop(self):
        self.running=False;task=self._task;self._task=None
        if task and task is not asyncio.current_task():
            task.cancel()
            try:await task
            except asyncio.CancelledError:pass
        self.ledger.audit("SESSION_STOP","manual stop");self.message="Мониторинг остановлен"
    async def activate_kill_switch(self):
        self.kill_switch_active=True
        self.ledger.set_state("kill_switch_active","true")
        await self.stop()
        remaining=[]
        for position in self.ledger.positions():
            quote=self.last_prices.get(position.symbol)
            if not quote or datetime.now(timezone.utc).timestamp()-quote.get("observed_at",0)>self.settings.max_data_age_seconds:
                remaining.append(position.symbol)
                continue
            exit_price=quote["bid"] if position.direction=="up" else quote["ask"]
            self.execution.close_position(position,exit_price,"emergency-kill-switch")
        self.ledger.audit("KILL_SWITCH_ACTIVATED",f"remaining_positions_without_quote={remaining}")
        self.message="АВАРИЙНЫЙ СТОП: новые входы запрещены; все позиции с доступной котировкой закрыты."
        if remaining:self.message+=f" Нет свежей котировки для закрытия: {', '.join(remaining)}."
        return self.dashboard()
    def reset_kill_switch(self):
        self.kill_switch_active=False
        self.ledger.set_state("kill_switch_active","false")
        self.message="Аварийный стоп снят вручную. Мониторинг не запущен."
        self.ledger.audit("KILL_SWITCH_RESET","manual reset")
        return self.dashboard()
    def dashboard(self):
        balance=self.ledger.balance();positions=self.ledger.positions();floating=self.unrealized_pnl();enriched=[]
        for p in positions:
            quote=self.last_prices.get(p.symbol,{"bid":p.entry_price,"ask":p.entry_price});mark=quote["bid"] if p.direction=="up" else quote["ask"]
            upnl=p.stake*((mark/p.entry_price)-1)*(1 if p.direction=="up" else -1)-p.stake*(2*self.settings.estimated_fee_bps/10000);floating+=upnl;enriched.append(p.model_copy(update={"unrealized_pnl":upnl}))
        signal_rows=[]
        for signal in self.last_signals:
            row=signal.model_dump(mode='json');row["historical_calibration"]=calibration_for_score(self.ledger,signal.score,self.settings.min_calibration_samples,self.settings.min_calibrated_win_rate_pct);signal_rows.append(row)
        return {"running":self.running,"mode":"PAPER — реальные сделки отключены","balance":balance,"equity":balance+floating,"unrealized_pnl":floating,"realized_pnl":self.ledger.realized_pnl(),"daily_pnl":self.ledger.daily_pnl()+floating,"signals":signal_rows,"positions":[p.model_dump(mode='json') for p in enriched],"message":self.message,"data_source":self.provider.name,"risk":{"daily_loss_limit_pct":self.settings.max_daily_loss_fraction*100,"consecutive_losses":self.ledger.consecutive_losses(),"max_open_positions":self.settings.max_open_positions,"max_total_exposure_pct":self.settings.max_total_exposure_fraction*100},"session":{"started_at":self.started_at.isoformat() if self.started_at else None,"deadline":self.session_deadline},"synthetic_trading_enabled":self.settings.allow_synthetic_paper_trades,"kill_switch_active":self.kill_switch_active,"calibration":{"required_for_entries":self.settings.require_calibrated_edge,"minimum_samples":self.settings.min_calibration_samples,"minimum_wilson_lower_bound_pct":self.settings.min_calibrated_win_rate_pct}}
