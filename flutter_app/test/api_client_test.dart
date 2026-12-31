import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:auto_trader_app/main.dart';

void main() {
  test('status request sends local API key and decodes JSON', () async {
    final client = MockClient((request) async {
      expect(request.url.path, '/api/status');
      expect(request.headers['x-api-key'], 'test-local-key');
      return http.Response(
        jsonEncode({'running': false, 'balance': 1000, 'mode': 'PAPER'}),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    final api = ApiClient(baseUrl: 'http://127.0.0.1:8765/', apiKey: 'test-local-key', client: client);
    final result = await api.getStatus();
    expect(result['running'], isFalse);
    expect(result['balance'], 1000);
    api.dispose();
  });

  test('API error response becomes a readable exception', () async {
    final client = MockClient((_) async => http.Response(jsonEncode({'detail': 'API key required'}), 401));
    final api = ApiClient(baseUrl: 'http://127.0.0.1:8765', apiKey: '', client: client);
    await expectLater(api.getStatus(), throwsA(isA<Exception>()));
    api.dispose();
  });

  test('start request sends selected session duration', () async {
    final client = MockClient((request) async {
      expect(request.method, 'POST');
      expect(request.url.path, '/api/start');
      expect(jsonDecode(request.body)['session_hours'], 5);
      return http.Response(jsonEncode({'running': true}), 200);
    });
    final api = ApiClient(baseUrl: 'http://127.0.0.1:8765', apiKey: '', client: client);
    final result = await api.start(5);
    expect(result['running'], isTrue);
    api.dispose();
  });
  test('cash ledger request is explicitly routed to virtual API endpoint', () async {
    final client = MockClient((request) async {
      expect(request.url.path, '/api/deposit');
      expect(jsonDecode(request.body), {'amount': 25.5, 'note': 'test ledger entry'});
      return http.Response(jsonEncode({'balance': 1025.5}), 200);
    });
    final api = ApiClient(baseUrl: 'http://127.0.0.1:8765', apiKey: '', client: client);
    final result = await api.cashEvent(true, 25.5, 'test ledger entry');
    expect(result['balance'], 1025.5);
    api.dispose();
  });

  test('performance request reads closed-trade statistics', () async {
    final client = MockClient((request) async {
      expect(request.url.path, '/api/performance');
      return http.Response(jsonEncode({'closed_trades': 42, 'patterns': [], 'wilson_95_pct': [20.0, 60.0]}), 200);
    });
    final api = ApiClient(baseUrl: 'http://127.0.0.1:8765', apiKey: '', client: client);
    final result = await api.getPerformance();
    expect(result['closed_trades'], 42);
    api.dispose();
  });

}
