from datetime import datetime,timezone
from .config import Settings
from .ledger import Ledger

class RiskManager:
    def __init__(self,settings:Settings,ledger:Ledger):
        self.settings=settings;self.ledger=ledger
        stored=self.ledger.get_state("risk_cooldown_until","")
        try:self.cooldown_until=float(stored) if stored else None
        except (TypeError,ValueError):self.cooldown_until=None
    def approve(self,unrealized_pnl:float=0.0)->tuple[bool,str]:
        day_start_equity=self.ledger.balance()-self.ledger.daily_pnl()-self.ledger.daily_cash_flow()
        daily=self.ledger.daily_pnl()+unrealized_pnl
        if daily<=-max(day_start_equity,0.0)*self.settings.max_daily_loss_fraction:return False,"Достигнут лимит дневного убытка с учётом плавающего PnL"
        if self.ledger.consecutive_losses()>=self.settings.max_consecutive_losses:
            now=datetime.now(timezone.utc).timestamp()
            if self.cooldown_until is None:
                self.cooldown_until=now+self.settings.cooldown_after_loss_seconds
                self.ledger.set_state("risk_cooldown_until",self.cooldown_until)
            if now<self.cooldown_until:return False,"Пауза после серии убыточных сделок"
            self.cooldown_until=None;self.ledger.set_state("risk_cooldown_until","")
            return True,"Пауза после серии убытков завершена; разрешена контрольная paper-сделка"
        if self.cooldown_until is not None:
            self.cooldown_until=None;self.ledger.set_state("risk_cooldown_until","")
        return True,"Риск-лимиты соблюдены"
    def stake(self)->float:
        balance=self.ledger.balance()
        total_capital_limit=balance*self.settings.max_total_exposure_fraction
        available=total_capital_limit-self.ledger.reserved_capital()
        return max(0.0,min(balance*self.settings.stake_fraction,available))
