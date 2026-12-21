import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:pharmasafe_app/screens/splash_screen.dart';

void main() {
  testWidgets('Keeps the brand visible until private storage is ready', (
    tester,
  ) async {
    final gate = Completer<void>();
    var ready = false;
    await tester.pumpWidget(
      MaterialApp(
        home: SplashScreen(
          initialize: () => gate.future,
          onReady: () => ready = true,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(ready, isFalse);
    expect(find.bySemanticsLabel('PharmaSafe'), findsOneWidget);
    gate.complete();
    await tester.pump();
    await tester.pumpAndSettle();
    expect(ready, isTrue);
  });

  testWidgets(
    'Reduced motion skips the intro and storage errors can be retried',
    (tester) async {
      var attempts = 0;
      var ready = false;
      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: SplashScreen(
              initialize: () async {
                if (++attempts == 1) throw StateError('locked');
              },
              onReady: () => ready = true,
            ),
          ),
        ),
      );
      await tester.pump();
      expect(ready, isFalse);
      await tester.tap(find.text('Retry'));
      await tester.pump();
      expect(attempts, 2);
      expect(ready, isTrue);
    },
  );
}
