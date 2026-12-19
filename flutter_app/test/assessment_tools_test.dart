import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:pharmasafe_app/models/triage_models.dart';
import 'package:pharmasafe_app/screens/progress_screen.dart';
import 'package:pharmasafe_app/services/report_export.dart';
import 'package:pharmasafe_app/theme/app_theme.dart';
import 'package:pharmasafe_app/widgets/pharma_widgets.dart';

SavedScanRecord scan(int age, {String version = 'v1', String mode = 'mode3'}) =>
    SavedScanRecord(
      id: '$age',
      mode: mode,
      title: 'Summary',
      summary: 'Details',
      urgency: 'self_care',
      createdAtIso: DateTime.utc(
        2026,
        1,
        31,
      ).subtract(Duration(days: age)).toIso8601String(),
      details: {
        'response': {
          'model_version': version,
          'gradcam_overlay_png_base64': 'private-photo',
          'traits': [
            {'trait': 'dry', 'display_name': 'Dry', 'probability': .42},
          ],
        },
      },
    );

void main() {
  testWidgets('Irrelevant photos have no assessment or quality scores', (
    tester,
  ) async {
    final response = Mode2Response.fromJson({
      'status': 'retake_required',
      'reason': 'unsupported_photo',
      'quality': {'passed': false},
    });
    expect(response.isIrrelevantImage, isTrue);
    expect(
      Mode2Response.fromJson({
        'status': 'retake_required',
        'reason': 'inconclusive',
      }).isIrrelevantImage,
      isFalse,
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.darkTheme(),
        home: Scaffold(
          body: QualityRetakeCard(
            quality: response.quality,
            irrelevant: response.isIrrelevantImage,
            onRetake: () {},
          ),
        ),
      ),
    );
    expect(find.text('Irrelevant image'), findsOneWidget);
    expect(find.text('Choose another photo'), findsOneWidget);
    expect(find.text('Sharpness'), findsNothing);
  });

  test(
    'Progress compares the selected model and includes window boundaries',
    () {
      final history = snapshots([
        scan(14),
        scan(7),
        scan(31),
        scan(0),
        scan(30),
        scan(1, version: 'v2'),
        scan(2, mode: 'mode1'),
      ]);
      expect(comparisonWindow(history, {}, 7).map((s) => s.id), ['0', '7']);
      expect(comparisonWindow(history, {}, 14).length, 3);
      expect(comparisonWindow(history, {}, 30).length, 4);
      expect(comparisonWindow(history, {'7'}, 14).length, 2);
      expect(comparisonWindow(history, {'0'}, 30).single.version, 'v2');
    },
  );
  test('PDF summary includes scores and omits image data', () {
    final report = reportText(scan(0));
    expect(report, contains('42%'));
    expect(report, isNot(contains('private-photo')));
  });
  testWidgets('Overlay slider responds and original mode hides overlay', (
    tester,
  ) async {
    final png = base64Decode(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme(),
        home: Scaffold(
          body: SingleChildScrollView(
            child: SizedBox(
              width: 330,
              child: GradCamViewerCard(
                originalBytes: png,
                gradcamBytes: png,
                accentColor: Colors.blue,
                caption: 'Focus',
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byType(Slider));
    await tester.pumpAndSettle();
    expect(find.text('50%'), findsOneWidget);
    await tester.tap(find.text('Original'));
    await tester.pumpAndSettle();
    expect(find.byType(Slider), findsNothing);
    expect(find.text('Model crop'), findsOneWidget);
  });
}
