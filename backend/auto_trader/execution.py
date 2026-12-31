"""Execution boundary. Only paper execution is usable in this build."""
from abc import ABC,abstractmethod
from .ledger import Ledger
from .models import Signal,MarketSnapshot,Position

class ExecutionAdapter(ABC):
    @abstractmethod
    def open_position(self,signal:Signal,snapshot:MarketSnapshot,stake:float)->int: ...
    @abstractmethod
    def close_position(self,position:Position,exit_price:float,reason:str)->bool: ...

class PaperExecutionAdapter(ExecutionAdapter):
    def __init__(self,ledger:Ledger,fee_bps:float=1.0,slippage_bps:float=0.5):
        self.ledger=ledger;self.fee_bps=fee_bps;self.slippage_bps=slippage_bps
    def open_position(self,signal:Signal,snapshot:MarketSnapshot,stake:float)->int:
        slip=self.slippage_bps/10000
        entry=snapshot.ask*(1+slip) if signal.direction=="up" else snapshot.bid*(1-slip)
        metadata={"patterns":[p.get("name") for p in signal.pattern_matches],"setups":[s.get("name") for s in signal.strategy_matches],"ensemble":signal.ensemble}
        return self.ledger.open_trade(signal.symbol,signal.direction,stake,entry,signal.score,"paper execution with spread/slippage",metadata)
    def close_position(self,position:Position,exit_price:float,reason:str)->bool:
        slip=self.slippage_bps/10000
        effective_exit=exit_price*(1-slip if position.direction=="up" else 1+slip)
        ret=((effective_exit/position.entry_price)-1)*(1 if position.direction=="up" else -1)
        gross=position.stake*ret;fees=position.stake*(2*self.fee_bps/10000)
        return self.ledger.close_trade(position.id,effective_exit,gross-fees,reason)

class DisabledLiveExecutionAdapter(ExecutionAdapter):
    """Fail-closed placeholder; no network order endpoint exists."""
    def open_position(self,signal:Signal,snapshot:MarketSnapshot,stake:float)->int: raise RuntimeError("Live execution is disabled until an approved official platform adapter is implemented")
    def close_position(self,position:Position,exit_price:float,reason:str)->bool: raise RuntimeError("Live execution is disabled until an approved official platform adapter is implemented")
