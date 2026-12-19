import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:pharmasafe_app/main.dart';
import 'package:pharmasafe_app/models/symptom_questions.dart';
import 'package:pharmasafe_app/models/triage_models.dart';
import 'package:pharmasafe_app/services/api_client.dart';
import 'package:pharmasafe_app/state/app_state.dart';

class _State extends AppState {
  _State()
    : super(
        accountId: 'test',
        username: 'test',
        token: 'test',
        onExpired: () {},
      );
  final requests = <Map<String, dynamic>>[];
  @override
  PharmaSafeApiClient get apiClient => PharmaSafeApiClient(
    baseUrl: 'https://example.test',
    httpClient: MockClient((request) async {
      requests.add(jsonDecode(request.body) as Map<String, dynamic>);
      return http.Response('{"recommended_next_mode":"mode2_photo_scan"}', 200);
    }),
  );
}

void main() {
  test(
    'Context prompts use words and selected symptoms without inferring answers',
    () {
      final selected = {'fever'};
      final questions = symptomQuestions('no rash', selected);
      expect(
        questions.expand((q) => q.options),
        containsAll(['discolored_patch', 'ring_border']),
      );
      expect(selected, {'fever'});
      expect(symptomQuestions('cutlery', {}), isEmpty);
      expect(
        symptomQuestions('', {'open_wound'}).first.options,
        contains('swelling'),
      );
    },
  );

  testWidgets('An urgent flag bypasses the review and remains in the request', (
    tester,
  ) async {
    FlutterSecureStorage.setMockInitialValues({});
    final state = _State();
    await tester.pumpWidget(PharmaSafeApp(appState: state));
    await tester.tap(find.text('Check Symptoms First'));
    await tester.pumpAndSettle();
    Future<void> reveal(Finder target) async {
      await tester.scrollUntilVisible(
        target,
        175,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
    }

    final flags = find.textContaining('Urgent Red-Flag');
    await reveal(flags);
    await tester.tap(flags);
    await tester.pumpAndSettle();
    final fever = find.text(prettifySnakeLabel('high_fever'));
    await reveal(fever);
    await tester.tap(fever);
    await tester.pumpAndSettle();
    await reveal(find.byType(TextField));
    await tester.enterText(find.byType(TextField), 'fever and cough');
    await tester.pumpAndSettle();
    final analyze = find.text('Analyze My Symptoms');
    await reveal(analyze);
    expect(find.text('Review related symptoms (optional)'), findsNothing);
    await tester.tap(analyze);
    await tester.pumpAndSettle();
    expect(state.requests.single['reported_red_flags'], ['high_fever']);
    expect(state.requests.single['symptom_chips'], isEmpty);
  });
  testWidgets(
    'Only confirmed details reach analysis, history and photo handoff',
    (tester) async {
      FlutterSecureStorage.setMockInitialValues({});
      final state = _State();
      await tester.pumpWidget(PharmaSafeApp(appState: state));
      await tester.tap(find.text('Check Symptoms First'));
      await tester.pumpAndSettle();
      final scroll = find.byType(Scrollable).first;
      await tester.scrollUntilVisible(
        find.byType(TextField),
        350,
        scrollable: scroll,
      );
      await tester.enterText(find.byType(TextField), 'fever');
      await tester.pumpAndSettle();
      Future<void> tap(Finder target) async {
        await tester.ensureVisible(target);
        await tester.pumpAndSettle();
        await tester.tap(target);
        await tester.pumpAndSettle();
      }

      final review = find.text('Review related symptoms (optional)');
      await tap(review);
      final ring = find.byKey(const ValueKey('detail-ring_border'));
      expect(ring, findsNothing);
      await tap(find.byKey(const ValueKey('detail-itchy')));
      expect(ring, findsOneWidget);
      await tap(find.text('Cancel'));
      await tap(review);
      expect(ring, findsNothing);
      await tap(find.byKey(const ValueKey('detail-itchy')));
      await tap(ring);
      await tap(find.byKey(const ValueKey('detail-itchy')));
      await tap(find.byKey(const ValueKey('detail-scaly_flaky')));
      await tap(find.text('Apply details'));
      expect(state.requests, isEmpty);
      await tap(find.text('Analyze My Symptoms'));
      final sent = state.requests.single;
      expect(sent['symptom_chips'], ['ring_border', 'scaly_flaky']);
      expect(sent.containsKey('duration_days'), isFalse);
      expect(
        state.history.single.details!['inputs']['symptom_chips'],
        sent['symptom_chips'],
      );
      await tester.scrollUntilVisible(
        find.text('Add photo'),
        200,
        scrollable: scroll,
      );
      await tap(find.text('Add photo'));
      expect(state.pendingFusion!.symptomChips, sent['symptom_chips']);
      state.setTab(1);
      await tester.pumpAndSettle();
      await tap(find.text('New scan').first);
      expect(state.pendingFusion, isNull);
      await tester.scrollUntilVisible(
        find.byType(TextField),
        350,
        scrollable: find.byType(Scrollable).first,
      );
      expect(review, findsNothing);
    },
  );
}
