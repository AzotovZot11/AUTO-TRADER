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
    def __init__(self,ledger:Ledger,fee_bps:float=1.0):self.ledger=ledger;self.fee_bps=fee_bps
    def open_position(self,signal:Signal,snapshot:MarketSnapshot,stake:float)->int:
        entry=snapshot.ask if signal.direction=="up" else snapshot.bid
        return self.ledger.open_trade(signal.symbol,signal.direction,stake,entry,signal.score,"paper execution")
    def close_position(self,position:Position,exit_price:float,reason:str)->bool:
        ret=((exit_price/position.entry_price)-1)*(1 if position.direction=="up" else -1); gross=position.stake*ret; fees=position.stake*(2*self.fee_bps/10000)
        return self.ledger.close_trade(position.id,exit_price,gross-fees,reason)
class DisabledLiveExecutionAdapter(ExecutionAdapter):
    """Fail-closed placeholder; no network order endpoint exists."""
    def open_position(self,signal:Signal,snapshot:MarketSnapshot,stake:float)->int: raise RuntimeError("Live execution is disabled until an approved official platform adapter is implemented")
    def close_position(self,position:Position,exit_price:float,reason:str)->bool: raise RuntimeError("Live execution is disabled until an approved official platform adapter is implemented")
