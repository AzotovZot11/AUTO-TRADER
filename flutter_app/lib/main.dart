import 'dart:async';
import 'dart:convert';
// Keep the SDK Material widgets for broad Flutter compatibility; the analyzer's
// suggested material_ui package is not a dependency of this standalone app.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

void main() => runApp(const AutoTraderApp());

const _bg = Color(0xFF090D16);
const _panel = Color(0xFF121A29);
const _accent = Color(0xFF42D6A4);
const _muted = Color(0xFF93A2B8);
const _danger = Color(0xFFFF647C);

class AutoTraderApp extends StatelessWidget {
  const AutoTraderApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'AUTO TRADER',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          brightness: Brightness.dark,
          scaffoldBackgroundColor: _bg,
          colorScheme: const ColorScheme.dark(
            primary: _accent,
            secondary: Color(0xFF7AA7FF),
            surface: _panel,
            error: _danger,
          ),
          useMaterial3: true,
          fontFamily: 'Roboto',
          cardTheme: CardThemeData(color: _panel, elevation: 0, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18))),
        ),
        home: const DashboardPage(),
      );
}

class ApiClient {
  final http.Client _client;
  String baseUrl;
  String apiKey;
  ApiClient({required this.baseUrl, required this.apiKey, http.Client? client}) : _client = client ?? http.Client();

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (apiKey.trim().isNotEmpty) 'x-api-key': apiKey.trim(),
      };

  Future<Map<String, dynamic>> getStatus() => _get('/api/status');
  Future<Map<String, dynamic>> getPerformance() => _get('/api/performance');
  Future<Map<String, dynamic>> start(double hours) => _post('/api/start', {'session_hours': hours});
  Future<Map<String, dynamic>> stop() => _post('/api/stop', {});
  Future<Map<String, dynamic>> kill() => _post('/api/kill', {});
  Future<Map<String, dynamic>> resetKill() => _post('/api/kill/reset', {});
  Future<Map<String, dynamic>> scan() => _post('/api/scan', {});
  Future<Map<String, dynamic>> cashEvent(bool deposit, double amount, String note) => _post(deposit ? '/api/deposit' : '/api/withdrawal', {'amount': amount, 'note': note});

  Future<Map<String, dynamic>> _get(String path) async {
    final response = await _client.get(Uri.parse('${baseUrl.replaceAll(RegExp(r'/+$'), '')}$path'), headers: _headers).timeout(const Duration(seconds: 12));
    return _decode(response);
  }

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) async {
    final response = await _client.post(
      Uri.parse('${baseUrl.replaceAll(RegExp(r'/+$'), '')}$path'),
      headers: _headers,
      body: jsonEncode(body),
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Map<String, dynamic> _decode(http.Response response) {
    final dynamic decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = decoded is Map ? decoded['detail'] : null;
      throw Exception(detail?.toString() ?? 'HTTP ${response.statusCode}');
    }
    if (decoded is! Map<String, dynamic>) throw const FormatException('Unexpected API response');
    return decoded;
  }

  void dispose() => _client.close();
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});
  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  final _storage = const FlutterSecureStorage();
  final _urlController = TextEditingController(text: 'http://192.168.1.100:8765');
  final _keyController = TextEditingController();
  ApiClient? _api;
  Map<String, dynamic> _status = {};
  Map<String, dynamic> _performance = {};
  bool _loading = false;
  bool _connected = false;
  String? _error;
  double _sessionHours = 1;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _loadConnection();
  }

  Future<void> _loadConnection() async {
    final prefs = await SharedPreferences.getInstance();
    if (!mounted) return;
    _urlController.text = prefs.getString('api_url') ?? _urlController.text;
    _keyController.text = await _storage.read(key: 'api_key') ?? '';
    _api = ApiClient(baseUrl: _urlController.text, apiKey: _keyController.text);
    await _refresh();
    if (!mounted) return;
    _timer = Timer.periodic(const Duration(seconds: 5), (_) {
      if (!_loading) _refresh(silent: true);
    });
  }

  Future<void> _saveConnection() async {
    final url = _urlController.text.trim();
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      _showError('Адрес должен начинаться с http:// или https://');
      return;
    }
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('api_url', url);
    await _storage.write(key: 'api_key', value: _keyController.text.trim());
    _api?.dispose();
    _api = ApiClient(baseUrl: url, apiKey: _keyController.text.trim());
    if (mounted) Navigator.of(context).pop();
    await _refresh();
  }

  Future<void> _refresh({bool silent = false}) async {
    if (_api == null || _loading) return;
    if (mounted) setState(() => _loading = true);
    try {
      final result = await _api!.getStatus();
      final performance = await _api!.getPerformance();
      if (!mounted) return;
      setState(() {
        _status = result;
        _performance = performance;
        _connected = true;
        _error = null;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _connected = false;
        _error = e.toString().replaceFirst('Exception: ', '');
        _loading = false;
      });
    }
  }

  Future<void> _action(Future<Map<String, dynamic>> Function() action) async {
    if (!mounted || _api == null || _loading) return;
    setState(() => _loading = true);
    try {
      final result = await action();
      final performance = await _api!.getPerformance();
      if (!mounted) return;
      setState(() {
        _status = result;
        _performance = performance;
        _connected = true;
        _error = null;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString().replaceFirst('Exception: ', '');
        _loading = false;
      });
    }
  }

  void _showError(String message) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  void _openSettings() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: _panel,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      builder: (context) => Padding(
        padding: EdgeInsets.fromLTRB(20, 20, 20, MediaQuery.of(context).viewInsets.bottom + 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Подключение к компьютеру', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            const Text('Телефон и компьютер должны быть в одной Wi-Fi сети. Укажи локальный IP компьютера и порт 8765.', style: TextStyle(color: _muted, height: 1.4)),
            const SizedBox(height: 16),
            TextField(controller: _urlController, keyboardType: TextInputType.url, decoration: const InputDecoration(labelText: 'Адрес API', hintText: 'http://192.168.1.10:8765', filled: true)),
            const SizedBox(height: 12),
            TextField(controller: _keyController, obscureText: true, decoration: const InputDecoration(labelText: 'Локальный API-ключ', filled: true)),
            const SizedBox(height: 18),
            SizedBox(width: double.infinity, child: FilledButton(onPressed: _saveConnection, child: const Text('Сохранить и подключиться'))),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    _timer?.cancel();
    _api?.dispose();
    _urlController.dispose();
    _keyController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final running = _status['running'] == true;
    final killed = _status['kill_switch_active'] == true;
    final signals = (_status['signals'] as List?) ?? const [];
    final latest = signals.isNotEmpty && signals.first is Map ? Map<String, dynamic>.from(signals.first as Map) : <String, dynamic>{};
    final gates = (latest['gates'] as List?) ?? const [];
    final positions = (_status['positions'] as List?) ?? const [];
    return Scaffold(
      appBar: AppBar(
        backgroundColor: _bg,
        title: const Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('AUTO TRADER', style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1.2, fontSize: 17)),
          Text('PAPER ENGINE  •  v0.3', style: TextStyle(color: _muted, fontSize: 10, letterSpacing: 1.4)),
        ]),
        actions: [
          IconButton(onPressed: _openSettings, icon: const Icon(Icons.tune_rounded)),
          Padding(padding: const EdgeInsets.only(right: 14), child: Icon(_connected ? Icons.wifi_rounded : Icons.wifi_off_rounded, color: _connected ? _accent : _danger)),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _refresh,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
          children: [
            _connectionBanner(),
            const SizedBox(height: 14),
            _controlCard(running, killed),
            const SizedBox(height: 14),
            _financeGrid(),
            const SizedBox(height: 8),
            _cashControls(),
            const SizedBox(height: 14),
            _sectionTitle('СТАТИСТИКА PAPER', '${_performance['closed_trades'] ?? 0} закрытых'),
            const SizedBox(height: 10),
            _performanceCard(),
            const SizedBox(height: 14),
            _sectionTitle('ФИЛЬТРАЦИЯ СИГНАЛА', '6 уровней проверки'),
            const SizedBox(height: 10),
            _gatesCard(gates, latest),
            const SizedBox(height: 14),
            _sectionTitle('ОТКРЫТЫЕ ПОЗИЦИИ', '${positions.length}'),
            const SizedBox(height: 10),
            _positionsCard(positions),
            const SizedBox(height: 14),
            _sectionTitle('СОСТОЯНИЕ СИСТЕМЫ', 'обновление каждые 5 сек.'),
            const SizedBox(height: 10),
            _systemCard(),
          ],
        ),
      ),
    );
  }

  Widget _connectionBanner() {
    final message = _error ?? (_status['message']?.toString() ?? 'Ожидание подключения');
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16), border: Border.all(color: _connected ? _accent.withValues(alpha: .28) : _danger.withValues(alpha: .25))),
      child: Row(children: [
        Icon(_connected ? Icons.check_circle_rounded : Icons.info_outline_rounded, color: _connected ? _accent : _danger),
        const SizedBox(width: 10),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(_connected ? 'СВЯЗЬ С ЯДРОМ УСТАНОВЛЕНА' : 'НЕТ СВЯЗИ С ЯДРОМ', style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, letterSpacing: .7)),
          const SizedBox(height: 3),
          Text(message, style: const TextStyle(color: _muted, fontSize: 12, height: 1.3)),
        ])),
        if (_loading) const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)),
      ]),
    );
  }

  Widget _controlCard(bool running, bool killed) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: const LinearGradient(colors: [Color(0xFF17263A), Color(0xFF111A2A)], begin: Alignment.topLeft, end: Alignment.bottomRight),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: _accent.withValues(alpha: .18)),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          const Text('УПРАВЛЕНИЕ СЕССИЕЙ', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w800, letterSpacing: 1, color: _muted)),
          _pill(killed ? 'АВАРИЙНЫЙ СТОП' : running ? 'МОНИТОРИНГ' : 'ОЖИДАНИЕ', killed ? _danger : running ? _accent : _muted),
        ]),
        const SizedBox(height: 16),
        Row(children: [
          Expanded(child: _sessionChoice(1)),
          const SizedBox(width: 10),
          Expanded(child: _sessionChoice(5)),
        ]),
        const SizedBox(height: 16),
        SizedBox(
          width: double.infinity,
          height: 62,
          child: FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: running ? const Color(0xFF33435A) : _accent, foregroundColor: running ? Colors.white : const Color(0xFF06130F), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16))),
            onPressed: !_connected || _loading || killed ? null : () => running ? _action(() => _api!.stop()) : _action(() => _api!.start(_sessionHours)),
            icon: Icon(running ? Icons.stop_rounded : Icons.play_arrow_rounded, size: 28),
            label: Text(running ? 'ОСТАНОВИТЬ' : 'ЗАПУСТИТЬ АНАЛИЗ', style: const TextStyle(fontWeight: FontWeight.w900, letterSpacing: 1.1, fontSize: 15)),
          ),
        ),
        const SizedBox(height: 10),
        Row(children: [
          Expanded(child: OutlinedButton.icon(
            style: OutlinedButton.styleFrom(foregroundColor: _danger, side: BorderSide(color: _danger.withValues(alpha: .45)), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12))),
            onPressed: !_connected || _loading || killed ? null : () => _confirmKill(),
            icon: const Icon(Icons.emergency_rounded, size: 18),
            label: const Text('АВАРИЙНЫЙ СТОП', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 11)),
          )),
          if (killed) ...[
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton(
              onPressed: !_connected || _loading ? null : () => _action(() async => _api!.resetKill()),
              child: const Text('СНЯТЬ БЛОКИРОВКУ', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 10)),
            )),
          ],
        ]),
        const SizedBox(height: 8),
        const Text('Режим PAPER: реальные ордера отключены. Кнопка аварийного стопа блокирует новые входы.', style: TextStyle(color: _muted, fontSize: 11, height: 1.4)),
      ]),
    );
  }

  Widget _sessionChoice(double hours) {
    final selected = _sessionHours == hours;
    return OutlinedButton(
      onPressed: () => setState(() => _sessionHours = hours),
      style: OutlinedButton.styleFrom(
        backgroundColor: selected ? _accent.withValues(alpha: .13) : Colors.transparent,
        foregroundColor: selected ? _accent : _muted,
        side: BorderSide(color: selected ? _accent : _muted.withValues(alpha: .25)),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
      child: Text('${hours.toInt()} ЧАС${hours == 1 ? '' : 'ОВ'}', style: const TextStyle(fontWeight: FontWeight.w800, letterSpacing: .6)),
    );
  }

  Widget _financeGrid() {
    final items = [
      ('БАЛАНС', _money(_status['balance']), Icons.account_balance_wallet_outlined, Colors.white),
      ('КАПИТАЛ', _money(_status['equity']), Icons.show_chart_rounded, _accent),
      ('РЕАЛИЗОВАНО', _money(_status['realized_pnl'], signed: true), Icons.receipt_long_rounded, _pnlColor(_status['realized_pnl'])),
      ('ЗА ДЕНЬ', _money(_status['daily_pnl'], signed: true), Icons.today_rounded, _pnlColor(_status['daily_pnl'])),
    ];
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 10,
      crossAxisSpacing: 10,
      childAspectRatio: 1.75,
      children: items.map((item) => Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16), border: Border.all(color: Colors.white.withValues(alpha: .04))),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          Row(children: [Icon(item.$3, size: 16, color: _muted), const SizedBox(width: 6), Text(item.$1, style: const TextStyle(color: _muted, fontSize: 10, fontWeight: FontWeight.w800, letterSpacing: .7))]),
          FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft, child: Text(item.$2, style: TextStyle(fontSize: 21, fontWeight: FontWeight.w800, color: item.$4))),
        ]),
      )).toList(),
    );
  }

  Widget _performanceCard() {
    final closed = (_performance['closed_trades'] as num?)?.toInt() ?? 0;
    final patterns = (_performance['patterns'] as List?) ?? const [];
    final setups = (_performance['setups'] as List?) ?? const [];
    if (_performance.isEmpty || closed == 0) return _emptyCard('Пока нет закрытых paper-сделок для статистики. Паттерны не получают оценку качества без фактических результатов.');
    final rate = (_performance['win_rate_pct'] as num?)?.toDouble();
    final expectancy = _performance['expectancy_per_trade'];
    final overallInterval = (_performance['wilson_95_pct'] as List?) ?? const [];
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: _statValue('WIN RATE', rate == null ? '—' : '${rate.toStringAsFixed(1)}%', _accent)),
          Expanded(child: _statValue('СРЕДНИЙ PnL', _money(expectancy, signed: true), _pnlColor(expectancy))),
          Expanded(child: _statValue('СДЕЛОК', '$closed', Colors.white)),
        ]),
        if (overallInterval.length == 2) Padding(padding: const EdgeInsets.only(top: 6), child: Text('Общий 95% Wilson CI: ${(overallInterval[0] as num).toStringAsFixed(1)}–${(overallInterval[1] as num).toStringAsFixed(1)}%', style: const TextStyle(color: _muted, fontSize: 10))),
        const SizedBox(height: 10),
        if (patterns.isNotEmpty) ...[
          const Text('ПАТТЕРНЫ ПО ФАКТИЧЕСКИМ РЕЗУЛЬТАТАМ', style: TextStyle(color: _muted, fontSize: 9, fontWeight: FontWeight.w800)),
          const SizedBox(height: 5),
          ...patterns.take(3).map((raw) => _performanceLine(raw as Map)),
        ],
        if (setups.isNotEmpty) ...[
          const SizedBox(height: 8),
          const Text('ТОРГОВЫЕ СЦЕНАРИИ', style: TextStyle(color: _muted, fontSize: 9, fontWeight: FontWeight.w800)),
          const SizedBox(height: 5),
          ...setups.take(3).map((raw) => _performanceLine(raw as Map)),
        ],
        const SizedBox(height: 8),
        const Text('Это наблюдаемая статистика paper-сделок, не прогноз. При выборке менее 30 сделок выводы ненадёжны.', style: TextStyle(color: _muted, fontSize: 10, height: 1.35)),
      ]),
    );
  }

  Widget _statValue(String label, String value, Color color) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(label, style: const TextStyle(color: _muted, fontSize: 9, fontWeight: FontWeight.w800)), const SizedBox(height: 4), Text(value, style: TextStyle(color: color, fontSize: 16, fontWeight: FontWeight.w900))]);

  Widget _performanceLine(Map raw) {
    final name = raw['name']?.toString() ?? '—';
    final trades = (raw['trades'] as num?)?.toInt() ?? 0;
    final rate = (raw['observed_win_rate_pct'] as num?)?.toDouble();
    final reliable = raw['reliable_sample'] == true;
    final interval = (raw['wilson_95_pct'] as List?) ?? const [];
    return Padding(padding: const EdgeInsets.symmetric(vertical: 3), child: Column(children: [
      Row(children: [Expanded(child: Text(name, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700))), Text(rate == null ? '—' : '${rate.toStringAsFixed(1)}%', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w800)), const SizedBox(width: 8), Text('$trades ${reliable ? 'сделок' : '• малая выборка'}', style: const TextStyle(color: _muted, fontSize: 9))]),
      if (interval.length == 2) Align(alignment: Alignment.centerRight, child: Text('95% CI ${(interval[0] as num).toStringAsFixed(1)}–${(interval[1] as num).toStringAsFixed(1)}%', style: const TextStyle(color: _muted, fontSize: 9))),
    ]));
  }

  Widget _cashControls() => Row(children: [
        Expanded(child: OutlinedButton.icon(
          onPressed: !_connected || _loading ? null : () => _cashDialog(true),
          icon: const Icon(Icons.add_circle_outline_rounded, size: 17),
          label: const Text('УЧЁТНЫЙ ВЗНОС', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800)),
        )),
        const SizedBox(width: 8),
        Expanded(child: OutlinedButton.icon(
          onPressed: !_connected || _loading ? null : () => _cashDialog(false),
          icon: const Icon(Icons.remove_circle_outline_rounded, size: 17),
          label: const Text('УЧЁТНОЕ СНЯТИЕ', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800)),
        )),
      ]);

  Future<void> _cashDialog(bool deposit) async {
    final amountController = TextEditingController();
    final noteController = TextEditingController();
    final amount = await showDialog<double>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(deposit ? 'Учётный взнос' : 'Учётное снятие'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(controller: amountController, keyboardType: const TextInputType.numberWithOptions(decimal: true), decoration: const InputDecoration(labelText: 'Сумма', hintText: '100.00')),
          const SizedBox(height: 10),
          TextField(controller: noteController, decoration: const InputDecoration(labelText: 'Комментарий (необязательно)')),
          const SizedBox(height: 10),
          const Text('Это запись в виртуальном журнале AUTO TRADER, не банковский перевод.', style: TextStyle(color: _muted, fontSize: 11)),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('Отмена')),
          FilledButton(onPressed: () {
            final parsed = double.tryParse(amountController.text.replaceAll(',', '.'));
            if (parsed == null || !parsed.isFinite || parsed <= 0) return;
            Navigator.pop(dialogContext, parsed);
          }, child: const Text('Подтвердить')),
        ],
      ),
    );
    final note = noteController.text.trim();
    amountController.dispose();
    noteController.dispose();
    if (!mounted || amount == null) return;
    await _action(() => _api!.cashEvent(deposit, amount, note));
  }

  Widget _sectionTitle(String title, String subtitle) => Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
        Text(title, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w900, letterSpacing: .9)),
        Text(subtitle, style: const TextStyle(fontSize: 10, color: _muted)),
      ]);

  Widget _gatesCard(List gates, Map<String, dynamic> signal) {
    final patterns = (signal['pattern_matches'] as List?) ?? const [];
    final setups = (signal['strategy_matches'] as List?) ?? const [];
    final ensemble = signal['ensemble'] is Map ? Map<String, dynamic>.from(signal['ensemble'] as Map) : <String, dynamic>{};
    if (gates.isEmpty) return _emptyCard('Пока нет сигнала для отображения фильтров.');
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16)),
      child: Column(children: [
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          Text(signal['symbol']?.toString() ?? '—', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
          Text('${signal['score'] ?? 0}/100', style: const TextStyle(color: _accent, fontWeight: FontWeight.w900)),
        ]),
        const SizedBox(height: 10),
        ...gates.map((raw) {
          final gate = Map<String, dynamic>.from(raw as Map);
          final passed = gate['passed'] == true;
          return Padding(
            padding: const EdgeInsets.symmetric(vertical: 7),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(passed ? Icons.check_circle_rounded : Icons.cancel_rounded, size: 18, color: passed ? _accent : _danger),
              const SizedBox(width: 9),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(gate['name']?.toString() ?? '', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text(gate['detail']?.toString() ?? '', style: const TextStyle(color: _muted, fontSize: 10, height: 1.35)),
              ])),
              Text((gate['score'] as num?)?.toStringAsFixed(0) ?? '0', style: const TextStyle(color: _muted, fontSize: 11)),
            ]),
          );
        }),
        if (patterns.isNotEmpty || setups.isNotEmpty) ...[
          const Divider(color: Color(0xFF29364A), height: 18),
          if (patterns.isNotEmpty)
            Align(alignment: Alignment.centerLeft, child: Text('ПАТТЕРНЫ: ${patterns.map((p) => (p as Map)['name']).take(8).join(', ')}${patterns.length > 8 ? ' и ещё ${patterns.length - 8}' : ''}', style: const TextStyle(color: _muted, fontSize: 10, height: 1.4))),
          if (setups.isNotEmpty)
            Align(alignment: Alignment.centerLeft, child: Text('СЦЕНАРИИ: ${setups.map((p) => (p as Map)['name']).join(', ')}', style: const TextStyle(color: _muted, fontSize: 10, height: 1.4))),
          if (ensemble.isNotEmpty)
            Align(alignment: Alignment.centerLeft, child: Text('ENSEMBLE: ${ensemble['direction']} • LONG ${ensemble['bullish_score']} / SHORT ${ensemble['bearish_score']} (не вероятность)', style: const TextStyle(color: _accent, fontSize: 10, height: 1.4))),
        ],
        const Divider(color: Color(0xFF29364A), height: 18),
        Text(signal['confidence_label']?.toString() ?? 'Оценка фильтров, не вероятность выигрыша', style: const TextStyle(color: _muted, fontSize: 10)),
      ]),
    );
  }

  Widget _positionsCard(List positions) {
    if (positions.isEmpty) return _emptyCard('Сейчас сделок нет. Система ожидает подходящий сигнал.');
    return Column(children: positions.map((raw) {
      final p = Map<String, dynamic>.from(raw as Map);
      final upnl = (p['unrealized_pnl'] as num?)?.toDouble() ?? 0;
      final up = p['direction'] == 'up';
      return Container(
        margin: const EdgeInsets.only(bottom: 8),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(15)),
        child: Row(children: [
          Icon(up ? Icons.trending_up_rounded : Icons.trending_down_rounded, color: up ? _accent : _danger),
          const SizedBox(width: 10),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${p['symbol']}  •  ${up ? 'LONG' : 'SHORT'}', style: const TextStyle(fontWeight: FontWeight.w800)),
            Text('Объём ${_money(p['stake'])}  •  вход ${p['entry_price']}', style: const TextStyle(color: _muted, fontSize: 10)),
          ])),
          Text(_money(upnl, signed: true), style: TextStyle(fontWeight: FontWeight.w800, color: _pnlColor(upnl))),
        ]),
      );
    }).toList());
  }

  Widget _systemCard() {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16)),
      child: Column(children: [
        _infoRow('Режим', _status['mode']?.toString() ?? 'PAPER'),
        _infoRow('Источник данных', _status['data_source']?.toString() ?? '—'),
        _infoRow('Серия убытков', '${(_status['risk'] as Map?)?['consecutive_losses'] ?? 0}'),
        _infoRow('Лимит позиций', '${(_status['risk'] as Map?)?['max_open_positions'] ?? 1}'),
        _infoRow('Лимит общего риска', '${(_status['risk'] as Map?)?['max_total_exposure_pct'] ?? 5}%'),
        _infoRow('Сессия', _status['running'] == true ? 'Активна' : 'Не запущена'),
        const SizedBox(height: 8),
        SizedBox(width: double.infinity, child: OutlinedButton.icon(onPressed: !_connected || _loading ? null : () => _action(() => _api!.scan()), icon: const Icon(Icons.radar_rounded, size: 17), label: const Text('СКАНИРОВАТЬ СЕЙЧАС'))),
      ]),
    );
  }

  Widget _infoRow(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          Text(label, style: const TextStyle(color: _muted, fontSize: 11)),
          Flexible(child: Text(value, textAlign: TextAlign.right, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700))),
        ]),
      );

  Widget _emptyCard(String text) => Container(
        width: double.infinity,
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(16)),
        child: Row(children: [const Icon(Icons.hourglass_empty_rounded, color: _muted), const SizedBox(width: 10), Expanded(child: Text(text, style: const TextStyle(color: _muted, fontSize: 12, height: 1.4)))]),
      );

  Widget _pill(String text, Color color) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
        decoration: BoxDecoration(color: color.withValues(alpha: .12), borderRadius: BorderRadius.circular(30)),
        child: Text(text, style: TextStyle(color: color, fontSize: 9, fontWeight: FontWeight.w900, letterSpacing: .5)),
      );

  Color _pnlColor(dynamic value) {
    final number = (value as num?)?.toDouble() ?? 0;
    return number > 0 ? _accent : number < 0 ? _danger : _muted;
  }

  String _money(dynamic value, {bool signed = false}) {
    final number = (value as num?)?.toDouble();
    if (number == null) return '—';
    final prefix = signed && number > 0 ? '+' : '';
    return '$prefix${number.toStringAsFixed(2)}';
  }

  Future<void> _confirmKill() async {
    final accepted = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Активировать аварийный стоп?'),
        content: const Text('Мониторинг будет остановлен, новые входы заблокированы. Открытые paper-позиции будут закрыты только при наличии свежей котировки.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Отмена')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: _danger), onPressed: () => Navigator.pop(context, true), child: const Text('АКТИВИРОВАТЬ')),
        ],
      ),
    );
    if (!mounted) return;
    if (accepted == true) await _action(() => _api!.kill());
  }
}
