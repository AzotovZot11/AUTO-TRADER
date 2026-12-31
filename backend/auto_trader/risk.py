from datetime import datetime,timezone
from .config import Settings
from .ledger import Ledger
class RiskManager:
    def __init__(self,settings:Settings,ledger:Ledger): self.settings=settings; self.ledger=ledger; self.cooldown_until=None
    def approve(self)->tuple[bool,str]:
        equity=self.ledger.balance(); daily=self.ledger.daily_pnl()
        if daily<=-equity*self.settings.max_daily_loss_fraction:return False,"Достигнут лимит дневного убытка"
        if self.ledger.consecutive_losses()>=self.settings.max_consecutive_losses:
            if self.cooldown_until is None:self.cooldown_until=datetime.now(timezone.utc).timestamp()+self.settings.cooldown_after_loss_seconds
            if datetime.now(timezone.utc).timestamp()<self.cooldown_until:return False,"Пауза после серии убыточных сделок"
            self.cooldown_until=None
            return True,"Пауза после серии убытков завершена; разрешена одна контрольная paper-сделка"
        return True,"Риск-лимиты соблюдены"
    def stake(self)->float:return max(0.0,self.ledger.balance()*self.settings.stake_fraction)
