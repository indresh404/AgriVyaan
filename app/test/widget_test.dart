import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:app/main.dart';

void main() {
  testWidgets('Agrivyaan app shows backend sign-in screen on launch', (
    WidgetTester tester,
  ) async {
    // Initialize SharedPreferences with empty values for test environment
    SharedPreferences.setMockInitialValues({});

    await tester.pumpWidget(const AgrivyaanApp());
    await tester.pump(const Duration(milliseconds: 2400));
    await tester.pumpAndSettle();

    // Unauthenticated launch lands on the backend phone + PIN sign-in screen.
    expect(find.text('AgriVyaan'), findsOneWidget);
    expect(find.text('Sign in'), findsOneWidget);
    expect(find.text('Create account'), findsOneWidget);
  });
}
