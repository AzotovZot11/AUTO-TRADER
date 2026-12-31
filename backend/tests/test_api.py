from fastapi.testclient import TestClient
from auto_trader import api
from auto_trader.config import Settings
from auto_trader.data import DemoMarketDataProvider
from auto_trader.engine import TradingEngine
from auto_trader.ledger import Ledger

def isolated_engine(tmp_path):
    return TradingEngine(Settings(),DemoMarketDataProvider(),Ledger(str(tmp_path/'api.sqlite3'),1000))

def test_health_and_status_endpoints(monkeypatch,tmp_path):
    monkeypatch.setattr(api,'engine',isolated_engine(tmp_path))
    client=TestClient(api.app)
    health=client.get('/api/health')
    status=client.get('/api/status')
    assert health.status_code==200 and health.json()['mode']=='paper-only'
    assert status.status_code==200 and status.json()['balance']==1000
    assert status.json()['kill_switch_active'] is False

def test_api_key_middleware_protects_control_endpoints(monkeypatch,tmp_path):
    monkeypatch.setenv('AUTO_TRADER_API_KEY','test-secret')
    monkeypatch.setattr(api,'engine',isolated_engine(tmp_path))
    client=TestClient(api.app)
    assert client.get('/api/health').status_code==200
    assert client.get('/api/status').status_code==401
    assert client.get('/api/status',headers={'x-api-key':'test-secret'}).status_code==200

def test_api_emergency_stop_and_manual_reset(monkeypatch,tmp_path):
    monkeypatch.delenv('AUTO_TRADER_API_KEY',raising=False)
    monkeypatch.setattr(api,'engine',isolated_engine(tmp_path))
    client=TestClient(api.app)
    stopped=client.post('/api/kill')
    assert stopped.status_code==200 and stopped.json()['kill_switch_active'] is True
    blocked=client.post('/api/start',json={'session_hours':1})
    assert blocked.status_code==400
    reset=client.post('/api/kill/reset')
    assert reset.status_code==200 and reset.json()['kill_switch_active'] is False
