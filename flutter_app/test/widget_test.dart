import 'package:flutter_test/flutter_test.dart';
import 'package:auto_trader_app/main.dart';

void main() {
  test('application root widget is constructible', () {
    expect(const AutoTraderApp(), isA<AutoTraderApp>());
  });
}
