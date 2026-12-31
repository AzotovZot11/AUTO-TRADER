import json,sqlite3,threading
from datetime import datetime,timezone
from pathlib import Path
from .models import Position

class Ledger:
    """Persistent paper ledger. All timestamps are UTC; cash events are bookkeeping only."""
    def __init__(self,path="data/auto_trader.sqlite3",initial_balance=1000):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock();self.db=sqlite3.connect(self.path,check_same_thread=False,timeout=20);self.db.row_factory=sqlite3.Row
        with self.lock:
            self.db.execute("PRAGMA journal_mode=WAL");self.db.execute("PRAGMA foreign_keys=ON")
            self.db.executescript('''
            CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY CHECK(id=1),initial_balance REAL NOT NULL,created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY AUTOINCREMENT,symbol TEXT NOT NULL,direction TEXT NOT NULL,stake REAL NOT NULL,entry REAL NOT NULL,opened TEXT NOT NULL,status TEXT NOT NULL,exit REAL,closed TEXT,pnl REAL NOT NULL DEFAULT 0,mode TEXT NOT NULL DEFAULT 'paper',score REAL NOT NULL DEFAULT 0,reason TEXT NOT NULL DEFAULT '',signal_details TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS cash_events(id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,amount REAL NOT NULL,note TEXT NOT NULL,created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT,symbol TEXT NOT NULL,direction TEXT NOT NULL,score REAL NOT NULL,eligible INTEGER NOT NULL,created TEXT NOT NULL,details TEXT NOT NULL,source TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,event TEXT NOT NULL,details TEXT NOT NULL,created TEXT NOT NULL);\n            CREATE TABLE IF NOT EXISTS system_state(key TEXT PRIMARY KEY,value TEXT NOT NULL,updated TEXT NOT NULL);
            ''')
            self.db.execute("INSERT OR IGNORE INTO account(id,initial_balance,created) VALUES(1,?,?)",(initial_balance,datetime.now(timezone.utc).isoformat()))
            existing={row['name'] for row in self.db.execute('PRAGMA table_info(trades)').fetchall()}
            for column,definition in [('pnl','REAL NOT NULL DEFAULT 0'),('mode',"TEXT NOT NULL DEFAULT 'paper'"),('score','REAL NOT NULL DEFAULT 0'),('reason',"TEXT NOT NULL DEFAULT ''"),('exit','REAL'),('closed','TEXT'),('signal_details',"TEXT NOT NULL DEFAULT '{}'")]:
                if column not in existing:self.db.execute(f'ALTER TABLE trades ADD COLUMN {column} {definition}')
            self.db.commit()
    def _now(self):return datetime.now(timezone.utc).isoformat()
    def _one(self,sql,args=()):return self.db.execute(sql,args).fetchone()
    def balance(self):
        with self.lock:
            row=self._one("SELECT initial_balance FROM account WHERE id=1");cash=self._one("SELECT COALESCE(SUM(CASE WHEN kind='deposit' THEN amount ELSE -amount END),0) v FROM cash_events")['v'];pnl=self._one("SELECT COALESCE(SUM(pnl),0) v FROM trades WHERE status='closed'")['v']
            return float(row['initial_balance']+cash+pnl)
    def realized_pnl(self):
        with self.lock:return float(self._one("SELECT COALESCE(SUM(pnl),0) v FROM trades WHERE status='closed'")['v'])
    def daily_pnl(self):
        with self.lock:return float(self._one("SELECT COALESCE(SUM(pnl),0) v FROM trades WHERE status='closed' AND substr(closed,1,10)=?",(datetime.now(timezone.utc).date().isoformat(),))['v'])
    def daily_cash_flow(self):
        with self.lock:return float(self._one("SELECT COALESCE(SUM(CASE WHEN kind='deposit' THEN amount ELSE -amount END),0) v FROM cash_events WHERE substr(created,1,10)=?",(datetime.now(timezone.utc).date().isoformat(),))['v'])
    def reserved_capital(self):
        with self.lock:return float(self._one("SELECT COALESCE(SUM(stake),0) v FROM trades WHERE status='open'")['v'])
    def consecutive_losses(self):
        with self.lock:
            rows=self.db.execute("SELECT pnl FROM trades WHERE status='closed' ORDER BY closed DESC,id DESC LIMIT 100").fetchall();count=0
            for r in rows:
                if r['pnl']>=0:break
                count+=1
            return count
    def record_signal(self,s,source=""):
        details=json.dumps({"gates":[g.model_dump(mode='json') for g in s.gates],"patterns":s.pattern_matches,"setups":s.strategy_matches,"ensemble":s.ensemble},ensure_ascii=False)
        with self.lock:self.db.execute("INSERT INTO signals(symbol,direction,score,eligible,created,details,source) VALUES(?,?,?,?,?,?,?)",(s.symbol,s.direction,s.score,int(s.eligible),s.created_at.isoformat(),details,source));self.db.commit()
    def open_trade(self,symbol,direction,stake,entry,score=0,reason="",metadata=None):
        if direction not in ('up','down') or stake<=0 or entry<=0:raise ValueError("Invalid paper trade")
        details=json.dumps(metadata or {},ensure_ascii=False)
        with self.lock:
            cur=self.db.execute("INSERT INTO trades(symbol,direction,stake,entry,opened,status,score,reason,signal_details) VALUES(?,?,?,?,?,'open',?,?,?)",(symbol,direction,stake,entry,self._now(),score,reason,details));self.db.commit();self.audit("PAPER_OPEN",f"{symbol} {direction} stake={stake:.4f} entry={entry}");return cur.lastrowid
    def close_trade(self,trade_id,exit_price,pnl,reason="expiry"):
        with self.lock:
            cur=self.db.execute("UPDATE trades SET status='closed',exit=?,closed=?,pnl=?,reason=reason||? WHERE id=? AND status='open'",(exit_price,self._now(),pnl,f"; close={reason}",trade_id));self.db.commit()
            if cur.rowcount:self.audit("PAPER_CLOSE",f"id={trade_id} exit={exit_price} pnl={pnl:.6f} reason={reason}")
            return cur.rowcount==1
    def positions(self):
        with self.lock:
            rows=self.db.execute("SELECT * FROM trades WHERE status='open' ORDER BY id DESC").fetchall()
            return [Position(id=r['id'],symbol=r['symbol'],direction=r['direction'],stake=r['stake'],entry_price=r['entry'],opened_at=datetime.fromisoformat(r['opened']),status=r['status']) for r in rows]
    def trades(self,limit=100):
        with self.lock:return [dict(r) for r in self.db.execute("SELECT * FROM trades ORDER BY id DESC LIMIT ?",(max(1,min(1000,limit)),)).fetchall()]
    def closed_trades(self):
        with self.lock:return [dict(r) for r in self.db.execute("SELECT * FROM trades WHERE status='closed' ORDER BY id ASC").fetchall()]
    def cash_event(self,kind,amount,note=''):
        if kind not in ('deposit','withdrawal') or amount<=0:raise ValueError('Некорректная денежная операция')
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                if kind=='withdrawal' and amount>max(0.0,self.balance()-self.reserved_capital()):raise ValueError('Недостаточно свободных средств: часть капитала зарезервирована открытыми позициями')
                self.db.execute("INSERT INTO cash_events(kind,amount,note,created) VALUES(?,?,?,?)",(kind,amount,note,self._now()));self.db.commit();self.audit("CASH_"+kind.upper(),f"amount={amount}; note={note}")
            except Exception:self.db.rollback();raise
    def cash_events(self):
        with self.lock:return [dict(r) for r in self.db.execute("SELECT * FROM cash_events ORDER BY id DESC").fetchall()]
    def audit(self,event,details):
        with self.lock:self.db.execute("INSERT INTO audit(event,details,created) VALUES(?,?,?)",(event,details,self._now()));self.db.commit()
    def audit_log(self,limit=200):
        with self.lock:return [dict(r) for r in self.db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?",(limit,)).fetchall()]
    def get_state(self,key,default=None):
        with self.lock:
            row=self._one("SELECT value FROM system_state WHERE key=?",(key,))
            return row["value"] if row else default
    def set_state(self,key,value):
        with self.lock:
            self.db.execute("INSERT INTO system_state(key,value,updated) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated",(key,str(value),self._now()))
            self.db.commit()
            self.audit("STATE_CHANGE",f"{key}={value}")
    def close(self):
        with self.lock:self.db.close()
