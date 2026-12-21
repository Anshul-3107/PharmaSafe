import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pharmasafe_app/services/api_client.dart';

import 'package:image_picker/image_picker.dart';
import 'package:pharmasafe_app/services/private_photo.dart';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:pharmasafe_app/main.dart';
import 'package:pharmasafe_app/models/triage_models.dart';
import 'package:pharmasafe_app/screens/mode1_screen.dart';
import 'package:pharmasafe_app/screens/mode2_screen.dart';
import 'package:pharmasafe_app/state/app_state.dart';
import 'package:pharmasafe_app/theme/app_theme.dart';

void _assertNeutralDarkColor(Color color, String label) {
  final r = (color.r * 255).round();
  final g = (color.g * 255).round();
  final b = (color.b * 255).round();
  // Neutral charcoal/black must never lean bluish (b significantly higher than r/g)
  expect(
    b - r <= 5 && b - g <= 5,
    isTrue,
    reason: '$label ($r,$g,$b) must be neutral dark, not bluish',
  );
}

class _AccountState extends AppState {
  _AccountState(this.handler, VoidCallback expire)
    : super(
        accountId: 'one',
        username: 'one',
        token: 'test',
        onExpired: expire,
      );
  final Future<http.Response> Function(http.Request) handler;

  @override
  PharmaSafeApiClient get apiClient => PharmaSafeApiClient(
    baseUrl: 'https://example.test/api/v1',
    token: token,
    httpClient: MockClient(handler),
  );
}

void main() {
  setUp(() {
    FlutterSecureStorage.setMockInitialValues({});
    SharedPreferences.setMockInitialValues({});
  });

  test('Error reports require consent and contain a category only', () async {
    var requests = 0;
    final state = _AccountState((request) async {
      requests++;
      expect(request.url.path, '/api/v1/diagnostics/');
      expect(jsonDecode(request.body), {'kind': 'framework'});
      return http.Response('{}', 200);
    }, () {});
    await state.reportError(framework: false);
    expect(requests, 0);
    await state.setDiagnostics(true);
    await state.reportError(framework: true);
    await state.reportError(framework: false);
    expect(requests, 1);
  });

  test(
    'Password changes require server confirmation before sign-out',
    () async {
      var expired = false;
      final state = _AccountState((request) async {
        expect(request.url.path, '/api/v1/auth/change-password/');
        expect(request.headers['Authorization'], 'Bearer test');
        final body = jsonDecode(request.body);
        expect(body['new_password'], 'replacement');
        return body['password'] == 'correct'
            ? http.Response('{"changed":true}', 200)
            : http.Response('{}', 400);
      }, () => expired = true);
      await expectLater(
        state.changePassword('wrong', 'replacement'),
        throwsA(isA<ApiException>()),
      );
      expect(expired, isFalse);
      await state.changePassword('correct', 'replacement');
      expect(expired, isTrue);
    },
  );

  test('Deletion clears only the confirmed account and signs out', () async {
    var expired = false;
    const vault = FlutterSecureStorage();
    await vault.write(key: 'pharmasafe_scan_history_one', value: '[]');
    await vault.write(key: 'pharmasafe_scan_history_two', value: 'untouched');
    final state = _AccountState((request) async {
      expect(request.url.path, '/api/v1/auth/delete/');
      return jsonDecode(request.body)['password'] == 'correct'
          ? http.Response('{"deleted":true}', 200)
          : http.Response('{}', 400);
    }, () => expired = true);
    await state.saveProfile('Local name', base64Decode('AQID'));
    final reopened = _AccountState(
      (_) async => http.Response('{}', 200),
      () {},
    );
    await reopened.init();
    expect(reopened.displayName, 'Local name');
    expect(reopened.profilePicture, [1, 2, 3]);
    await expectLater(
      state.deleteAccount('wrong'),
      throwsA(isA<ApiException>()),
    );
    expect(expired, isFalse);
    expect(await vault.read(key: 'pharmasafe_scan_history_one'), '[]');
    expect(await state.deleteAccount('correct'), isTrue);
    expect(expired, isTrue);
    expect(await vault.read(key: 'pharmasafe_scan_history_one'), isNull);
    expect(await vault.read(key: 'local_profile_one'), isNull);
    expect(await vault.read(key: 'pharmasafe_scan_history_two'), 'untouched');
  });

  test('Transport blocks remote HTTP and disables redirects', () async {
    var sent = 0;
    final transport = MockClient((request) async {
      sent++;
      expect(request.followRedirects, isFalse);
      return http.Response('{}', 200);
    });
    PharmaSafeApiClient client(String host) =>
        PharmaSafeApiClient(baseUrl: host, httpClient: transport);
    await expectLater(
      client('http://api.example.test').account('login'),
      throwsA(isA<ApiException>()),
    );
    await expectLater(
      client('http://api.example.test').fetchCatalog(),
      throwsA(isA<ApiException>()),
    );
    expect(sent, 0);
    await client('https://api.example.test').account('login');
    await client('http://127.0.0.1:8000').account('login');
    expect(sent, 2);
  });

  test('Photo uploads omit embedded text', () async {
    final source = base64Decode(
      'iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFnRFWHRDb21tZW50AHByaXZhdGUtbWFya2VyKnc8IwAAAAtJREFUeJxjYEAGAAAOAAGpkXOxAAAAAElFTkSuQmCC',
    );
    final result = await privatePhoto(XFile.fromData(source));
    expect(latin1.decode(source), contains('private-marker'));
    expect(latin1.decode(result), isNot(contains('private-marker')));
    expect(result.take(4), [137, 80, 78, 71]);
  });

  testWidgets('Signed out users must sign in or register before scans', (
    tester,
  ) async {
    await tester.pumpWidget(const AccountGate());
    expect(find.bySemanticsLabel('PharmaSafe'), findsOneWidget);
    expect(find.text('Create account'), findsNothing);
    await tester.pumpAndSettle();
    expect(find.text('Skin & Wound Photo Scan'), findsNothing);
    expect(find.text('Medical Disclaimer'), findsOneWidget);
    expect(find.text('Create account'), findsNothing);
    final button = find.widgetWithText(FilledButton, 'I Understand & Continue');
    expect(tester.widget<FilledButton>(button).onPressed, isNull);
    await tester.ensureVisible(find.byType(CheckboxListTile));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(Checkbox));
    await tester.pumpAndSettle();
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Create account'));
    await tester.pumpAndSettle();
    expect(find.text('Create your account'), findsOneWidget);
    await tester.tap(find.text('Create account'));
    await tester.pumpAndSettle();
    expect(find.textContaining('3 to 40'), findsOneWidget);

    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pumpWidget(const AccountGate());
    await tester.pumpAndSettle();
    expect(find.text('Medical Disclaimer'), findsNothing);
    expect(find.text('Create account'), findsOneWidget);
  });

  testWidgets('Revised disclaimer appears on narrow screens with large text', (
    tester,
  ) async {
    SharedPreferences.setMockInitialValues({
      'medical_disclaimer_acknowledged': 'Old wording',
    });
    tester.view.physicalSize = const Size(320, 620);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.6;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await tester.pumpWidget(const AccountGate());
    await tester.pumpAndSettle();
    expect(find.text('Before you continue'), findsOneWidget);
    await tester.ensureVisible(find.text('I Understand & Continue'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  test(
    'New accounts do not inherit other accounts or unassigned history',
    () async {
      final entry = jsonEncode([
        {
          'id': 'old',
          'mode': 'mode1',
          'title': 'old',
          'summary': 'old',
          'urgency': 'self_care',
          'created_at': '2026-11-01',
        },
      ]);
      SharedPreferences.setMockInitialValues({
        'pharmasafe_scan_history': entry,
        'pharmasafe_scan_history_first': entry,
      });
      final second = AppState(
        accountId: 'second',
        username: 'second',
        token: 'test',
        onExpired: () {},
      );
      await second.init();
      expect(second.history, isEmpty);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getKeys(), isEmpty);
      const vault = FlutterSecureStorage();
      expect(await vault.read(key: 'pharmasafe_scan_history'), entry);
      AppState firstAccount() => AppState(
        accountId: 'first',
        username: 'first',
        token: 'test',
        onExpired: () {},
      );
      final first = firstAccount();
      await first.init();
      final record = first.history.single;
      await first.setSaveHistory(false);
      await first.clearHistory();
      final reopened = firstAccount();
      await reopened.init();
      expect(reopened.saveHistory, isFalse);
      await reopened.addHistoryRecord(record);
      expect(reopened.history, isEmpty);
      expect(await vault.read(key: 'pharmasafe_scan_history_first'), isNull);
    },
  );

  test('Dark theme uses pure neutral blacks/charcoals without bluish tint', () {
    final dark = AppTheme.darkTheme();
    _assertNeutralDarkColor(dark.scaffoldBackgroundColor, 'scaffoldBg');
    _assertNeutralDarkColor(dark.colorScheme.surface, 'surface');
    _assertNeutralDarkColor(
      dark.colorScheme.surfaceContainer,
      'surfaceContainer',
    );
    _assertNeutralDarkColor(
      dark.colorScheme.surfaceContainerHigh,
      'surfaceContainerHigh',
    );
    expect(dark.cardTheme.surfaceTintColor, Colors.transparent);
    expect(dark.appBarTheme.surfaceTintColor, Colors.transparent);
    expect(dark.navigationBarTheme.surfaceTintColor, Colors.transparent);
  });

  test('API models parse backend JSON contracts accurately', () {
    final m1 = Mode1Response.fromJson({
      'mode': 'mode1',
      'status': 'confident',
      'top1': {'class_id': 3, 'label': 'fungal_ringworm', 'probability': 0.84},
      'top3_differential': [
        {'class_id': 3, 'label': 'fungal_ringworm', 'probability': 0.84},
        {'class_id': 1, 'label': 'eczema_dermatitis', 'probability': 0.11},
      ],
      'recommended_next_mode': 'mode2_photo_scan',
      'triage': {
        'display_name': 'Fungal Skin Infection (Tinea / Ringworm)',
        'category': 'infectious_fungal',
        'urgency': 'pharmacist_or_gp',
        'urgency_escalated': false,
        'contagious': true,
        'contagious_note': 'Spreads via skin contact.',
        'cautions': [],
        'first_aid_and_care': ['Keep dry.'],
        'otc_guidance': ['Terbinafine 1% cream.'],
        'do_not_do': ['Do not apply steroid creams.'],
        'red_flags': ['Scalp involvement.'],
        'disclaimer': 'Informational only.',
      },
    });
    expect(m1.top1?.label, 'fungal_ringworm');
    expect(m1.recommendedNextMode, 'mode2_photo_scan');
    expect(m1.triage?.contagious, isTrue);

    final m2Retake = Mode2Response.fromJson({
      'mode': 'mode2',
      'status': 'retake_required',
      'quality': {
        'passed': false,
        'quality_grade': 'poor',
        'width': 64,
        'height': 64,
        'blur_score': 8.2,
        'mean_brightness': 18.0,
        'skin_pixel_ratio': 0.01,
        'warnings': [],
        'blocking_reasons': ['Photo is too blurry.'],
      },
      'triage': {
        'display_name': 'Uncertain',
        'category': 'uncertain',
        'urgency': 'pharmacist_or_gp',
        'urgency_escalated': false,
        'contagious': null,
        'contagious_note': '',
        'cautions': [],
        'first_aid_and_care': [],
        'otc_guidance': [],
        'do_not_do': [],
        'red_flags': [],
        'disclaimer': 'Informational only.',
      },
    });
    expect(m2Retake.isRetakeRequired, isTrue);
    expect(m2Retake.quality.blockingReasons, contains('Photo is too blurry.'));

    final m3 = Mode3Response.fromJson({
      'mode': 'mode3',
      'status': 'ok',
      'quality': {
        'passed': true,
        'quality_grade': 'good',
        'width': 512,
        'height': 512,
        'blur_score': 85.0,
        'mean_brightness': 140.0,
        'skin_pixel_ratio': 0.45,
        'warnings': [],
        'blocking_reasons': [],
      },
      'traits': [
        {
          'trait_id': 0,
          'trait': 'acne_blemishes',
          'display_name': 'Acne & Blemishes',
          'probability': 0.89,
          'threshold': 0.5,
          'detected': true,
        },
      ],
      'detected_traits': ['acne_blemishes'],
      'routine': {
        'inferred_profile': {'skin_type': 'Oily'},
        'targeted_traits': [
          {'trait': 'acne_blemishes', 'display_name': 'Acne & Blemishes'},
        ],
        'am_routine': {
          'step_1_cleanse': 'Gentle gel cleanser',
          'step_2_actives': [
            {'ingredient': 'Niacinamide', 'concentration': '4%'},
          ],
          'step_3_moisturize': 'Oil-free gel-cream',
          'step_4_protect': 'SPF 50+',
        },
        'pm_routine': {
          'step_1_cleanse': 'Gentle gel cleanser',
          'step_2_schedule': {
            'mode': 'alternating_nights',
            'night_a': [
              {'ingredient': 'Retinol', 'concentration': '0.2%'},
            ],
            'night_b': [
              {'ingredient': 'Salicylic Acid', 'concentration': '2%'},
            ],
            'note': 'Alternate Night A and Night B.',
          },
          'step_3_moisturize': 'Oil-free gel-cream',
        },
        'active_conflicts_resolved': ['Separated Retinol and Salicylic Acid.'],
        'safety_warnings': [],
        'disclaimer': 'Cosmetic guidance only.',
      },
      'gradcam_trait': 'acne_blemishes',
      'gradcam_overlay_png_base64': base64Encode([137, 80, 78, 71]),
    });
    expect(m3.routine?.pmRoutine.step2Schedule.isAlternating, isTrue);
    expect(m3.gradcamBytes, isNotNull);
  });

  testWidgets('Theme switcher changes Light/Dark/System and tabs navigate', (
    tester,
  ) async {
    final appState = AppState(
      accountId: 'test',
      username: 'tester',
      token: 'test',
      onExpired: () {},
    );
    await tester.pumpWidget(PharmaSafeApp(appState: appState));
    await tester.pumpAndSettle();

    expect(find.text('PharmaSafe'), findsOneWidget);
    expect(find.text('Skin & Wound Photo Scan'), findsOneWidget);

    // Home should not contain dev status, theme switcher, or local history
    expect(AppState.defaultBaseUrl, 'http://127.0.0.1:8000/api/v1');
    expect(find.text('Auto'), findsNothing);
    expect(find.text('Recent Local Checks'), findsNothing);
    expect(find.text('API Offline'), findsNothing);
    expect(find.text('API Online'), findsNothing);

    await appState.addHistoryRecord(
      const SavedScanRecord(
        id: 'test-1',
        mode: 'mode2',
        title: 'Eczema Screening',
        urgency: 'self_care',
        summary: 'Top visual match 88%',
        createdAtIso: '2026-12-01T18:30:00Z',
        details: {
          'inputs': {'reported_red_flags': <String>[]},
          'response': {
            'status': 'confident',
            'quality': {
              'passed': true,
              'quality_grade': 'good',
              'width': 512,
              'height': 512,
              'blur_score': 92.0,
              'mean_brightness': 138.0,
              'skin_pixel_ratio': 0.54,
              'warnings': <String>[],
              'blocking_reasons': <String>[],
            },
            'top1': {
              'class_id': 1,
              'label': 'eczema_dermatitis',
              'probability': 0.88,
            },
            'top3_differential': [
              {
                'class_id': 1,
                'label': 'eczema_dermatitis',
                'probability': 0.88,
              },
              {
                'class_id': 2,
                'label': 'contact_dermatitis',
                'probability': 0.09,
              },
            ],
            'triage': {
              'display_name': 'Eczema / Dermatitis Screening',
              'category': 'inflammatory',
              'urgency': 'self_care',
              'urgency_escalated': false,
              'contagious': false,
              'contagious_note': 'Eczema is not contagious.',
              'cautions': ['Patch test new moisturizers first.'],
              'first_aid_and_care': ['Apply fragrance-free ceramide cream.'],
              'otc_guidance': ['Short-term 1% hydrocortisone for flare-ups.'],
              'do_not_do': ['Avoid harsh fragranced soaps.'],
              'red_flags': ['Honey-colored oozing or spreading warmth.'],
              'disclaimer': 'Informational screening only.',
            },
          },
        },
      ),
    );

    // Open Settings and switch theme Dark -> Light -> System Default
    expect(find.byTooltip('Scan history'), findsNothing);
    expect(find.byIcon(Icons.menu_rounded), findsOneWidget);
    await tester.tap(find.byTooltip('Settings'));
    await tester.pumpAndSettle();

    expect(find.text('Backend API Connection'), findsNothing);
    expect(find.text('Privacy & Local Storage'), findsNothing);

    // Inline history list should NOT be on Settings; only the History button
    expect(find.text('History'), findsOneWidget);
    expect(find.text('1 saved check on this device'), findsOneWidget);
    expect(find.text('Eczema Screening'), findsNothing);
    expect(find.text('Clear All'), findsNothing);

    expect(find.text('Delete account'), findsNothing);
    expect(find.text('Sign out'), findsNothing);
    await tester.tap(find.text('Account Management'));
    await tester.pumpAndSettle();
    expect(find.text('Username'), findsOneWidget);
    expect(find.text('Delete account'), findsOneWidget);
    expect(find.text('Sign out'), findsOneWidget);
    await tester.tap(find.text('Display name'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'New name');
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(appState.displayName, 'New name');
    expect(appState.username, 'tester');
    await tester.tap(find.text('Change password'));
    await tester.pumpAndSettle();
    final fields = find.byType(TextField);
    await tester.enterText(fields.at(0), 'current');
    await tester.enterText(fields.at(1), 'replacement');
    await tester.enterText(fields.at(2), 'different');
    await tester.tap(find.text('Save password'));
    await tester.pumpAndSettle();
    expect(find.text('New passwords do not match.'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('New name'), findsOneWidget);
    expect(find.text('Dark Theme'), findsNothing);
    await tester.tap(find.text('App Theme'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Dark Theme'));
    await tester.pumpAndSettle();
    expect(appState.themeMode, ThemeMode.dark);

    await tester.tap(find.text('Light Theme'));
    await tester.pumpAndSettle();
    expect(appState.themeMode, ThemeMode.light);

    await tester.tap(find.text('System Default'));
    await tester.pumpAndSettle();
    expect(appState.themeMode, ThemeMode.system);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('System Default'), findsOneWidget);
    expect(find.text('Dark Theme'), findsNothing);

    expect(find.text('Save scan history'), findsNothing);
    await tester.scrollUntilVisible(
      find.text('Medical Disclaimer'),
      150,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Medical Disclaimer'));
    await tester.pumpAndSettle();
    expect(find.text('Medication safety'), findsOneWidget);
    expect(find.text('I Understand & Continue'), findsNothing);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Privacy'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Privacy'));
    await tester.pumpAndSettle();
    expect(find.text('Share app error reports'), findsOneWidget);
    expect(find.text('Save scan history'), findsOneWidget);
    await tester.ensureVisible(find.text('Clear saved data'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Clear saved data'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(appState.history, hasLength(1));
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Privacy Policy'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Privacy Policy'));
    await tester.pump();
    await tester.runAsync(() => rootBundle.loadString('assets/privacy.md'));
    await tester.pumpAndSettle();
    expect(find.text('Account information'), findsOneWidget);
    await tester.tap(find.text('Photos and assessment answers'));
    await tester.pumpAndSettle();
    expect(
      find.textContaining('When you request an assessment'),
      findsOneWidget,
    );
    await tester.pageBack();
    await tester.pumpAndSettle();

    // Tap History button -> navigates to History page
    await tester.scrollUntilVisible(
      find.text('History'),
      -150,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(find.text('History'));
    await tester.pumpAndSettle();
    expect(find.text('Scan History'), findsOneWidget);
    expect(find.text('Eczema Screening'), findsOneWidget);
    expect(find.text('Clear All'), findsOneWidget);

    // Tap history item -> navigates to History Detail page with full details
    await tester.tap(find.text('Eczema Screening'));
    await tester.pumpAndSettle();
    expect(find.text('Skin Scan Details'), findsOneWidget);
    expect(find.text('Eczema / Dermatitis Screening'), findsOneWidget);
    expect(find.text('Visual AI Top-3 Differential'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('First Aid & Safe Care'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('First Aid & Safe Care'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Apply fragrance-free ceramide cream.'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Apply fragrance-free ceramide cream.'), findsOneWidget);

    // Back from Detail -> History -> Settings -> Home
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Scan History'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Settings'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();

    expect(find.byType(NavigationBar), findsNothing);
    expect(find.textContaining('MODE 1'), findsNothing);
    expect(find.textContaining('MODE 2'), findsNothing);
    expect(find.textContaining('MODE 3'), findsNothing);
    expect(find.textContaining('Mode 1'), findsNothing);
    expect(find.textContaining('Mode 2'), findsNothing);
    expect(find.textContaining('Mode 3'), findsNothing);

    // Navigate via Home dashboard cards and return with AppBar back arrow
    await tester.tap(find.text('Check Symptoms First'));
    await tester.pumpAndSettle();
    expect(find.text('Symptom Check'), findsOneWidget);
    await tester.tap(
      find.descendant(
        of: find.byType(Mode1Screen),
        matching: find.byTooltip('Back'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Skin & Wound Photo Scan'));
    await tester.pumpAndSettle();
    expect(find.text('Medical Skin Scan'), findsOneWidget);
    await tester.tap(
      find.descendant(
        of: find.byType(Mode2Screen),
        matching: find.byTooltip('Back'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Skincare & Face Routine'));
    await tester.pumpAndSettle();
    expect(find.text('Skincare Studio'), findsOneWidget);
    for (final label in ['Sun Tan', 'Dullness']) {
      await tester.ensureVisible(find.text(label));
      await tester.pumpAndSettle();
      await tester.tap(find.text(label));
      await tester.pumpAndSettle();
    }
    for (final label in ['Sun Tan', 'Dullness']) {
      expect(
        tester
            .widget<FilterChip>(find.widgetWithText(FilterChip, label))
            .selected,
        isTrue,
      );
    }
    await tester.tap(find.text('New scan'));
    await tester.pumpAndSettle();
    for (final label in ['Sun Tan', 'Dullness']) {
      expect(
        tester
            .widget<FilterChip>(find.widgetWithText(FilterChip, label))
            .selected,
        isFalse,
      );
    }
  });

  testWidgets(
    'Home and all tabs render without horizontal overflow on narrow phones',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(360, 780));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final appState = AppState(
        accountId: 'test',
        username: 'tester',
        token: 'test',
        onExpired: () {},
      );
      await appState.addHistoryRecord(
        const SavedScanRecord(
          id: 'overflow-1',
          mode: 'mode3',
          title: 'Skincare Face Analysis',
          urgency: 'self_care',
          summary: 'Routine for Under-Eye Dark Circles, Fine Lines & Aging',
          createdAtIso: '2026-12-01T19:04:00Z',
        ),
      );
      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(
            size: Size(360, 780),
            textScaler: TextScaler.linear(1.25),
          ),
          child: PharmaSafeApp(appState: appState),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Skin & Wound Photo Scan'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.tap(find.byTooltip('Settings'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      await tester.scrollUntilVisible(
        find.text('History'),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
      await tester.tap(find.text('History'));
      await tester.pumpAndSettle();
      expect(find.text('Skincare Face Analysis'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'AppBar back arrow and back stack return to previous screen before quitting',
    (tester) async {
      final appState = AppState(
        accountId: 'test',
        username: 'tester',
        token: 'test',
        onExpired: () {},
      );
      await tester.pumpWidget(PharmaSafeApp(appState: appState));
      await tester.pumpAndSettle();

      expect(appState.activeTabIndex, 0);
      expect(appState.canGoBackTab, isFalse);

      // Home -> Symptoms (1) -> Skin Scan (2) via Fusion handoff
      await tester.tap(find.text('Check Symptoms First'));
      await tester.pumpAndSettle();
      expect(appState.activeTabIndex, 1);
      expect(appState.canGoBackTab, isTrue);

      appState.handoffSymptomsToMode2Fusion(
        const PendingFusionContext(
          symptomText: 'itchy rash',
          symptomChips: ['itchy'],
          bodyPart: 'arms_legs',
          reportedRedFlags: [],
          pregnantOrNursing: false,
        ),
      );
      await tester.pumpAndSettle();
      expect(appState.activeTabIndex, 2);

      await tester.tap(find.text('New scan'));
      await tester.pumpAndSettle();
      expect(appState.pendingFusion, isNull);
      expect(find.text('Medical Skin Scan'), findsOneWidget);

      // Tap AppBar back arrow on Skin Scan -> goes back to Symptoms (1)
      await tester.tap(
        find.descendant(
          of: find.byType(Mode2Screen),
          matching: find.byTooltip('Back'),
        ),
      );
      await tester.pumpAndSettle();
      expect(appState.activeTabIndex, 1);

      // Tap AppBar back arrow on Symptoms -> goes back to Home (0)
      await tester.tap(find.text('New scan'));
      await tester.pumpAndSettle();
      expect(find.text('Symptom Check'), findsOneWidget);
      await tester.tap(
        find.descendant(
          of: find.byType(Mode1Screen),
          matching: find.byTooltip('Back'),
        ),
      );
      await tester.pumpAndSettle();
      expect(appState.activeTabIndex, 0);
      expect(appState.canGoBackTab, isFalse);
    },
  );

  testWidgets(
    'Home hides saved routine and HistoryDetail shows full skincare details',
    (tester) async {
      final sampleMode3Json = {
        'mode': 'mode3',
        'status': 'ok',
        'quality': {
          'passed': true,
          'quality_grade': 'good',
          'width': 512,
          'height': 512,
          'blur_score': 85.0,
          'mean_brightness': 140.0,
          'skin_pixel_ratio': 0.45,
          'warnings': <String>[],
          'blocking_reasons': <String>[],
        },
        'traits': [
          {
            'trait_id': 0,
            'trait': 'acne_blemishes',
            'display_name': 'Acne & Blemishes',
            'probability': 0.89,
            'threshold': 0.5,
            'detected': true,
          },
        ],
        'detected_traits': ['acne_blemishes'],
        'routine': {
          'inferred_profile': {'skin_type': 'Oily'},
          'targeted_traits': [
            {'trait': 'acne_blemishes', 'display_name': 'Acne & Blemishes'},
          ],
          'am_routine': {
            'step_1_cleanse': 'Gentle gel cleanser',
            'step_2_actives': [
              {'ingredient': 'Niacinamide', 'concentration': '4%'},
            ],
            'step_3_moisturize': 'Oil-free gel-cream',
            'step_4_protect': 'SPF 50+',
          },
          'pm_routine': {
            'step_1_cleanse': 'Gentle gel cleanser',
            'step_2_schedule': {
              'mode': 'alternating_nights',
              'night_a': [
                {'ingredient': 'Retinol', 'concentration': '0.2%'},
              ],
              'night_b': [
                {'ingredient': 'Salicylic Acid', 'concentration': '2%'},
              ],
              'note': 'Alternate Night A and Night B.',
            },
            'step_3_moisturize': 'Oil-free gel-cream',
          },
          'active_conflicts_resolved': [
            'Separated Retinol and Salicylic Acid.',
          ],
          'safety_warnings': <String>[],
          'disclaimer': 'Cosmetic guidance only.',
        },
      };

      SharedPreferences.setMockInitialValues({
        'pharmasafe_saved_routine_test': jsonEncode(sampleMode3Json),
        'pharmasafe_scan_history_test': jsonEncode([
          {
            'id': 'legacy-mode3',
            'mode': 'mode3',
            'title': 'Skincare Face Analysis',
            'urgency': 'self_care',
            'summary': 'Routine for Acne & Blemishes',
            'created_at_iso': '2026-12-01T19:00:00Z',
          },
        ]),
      });

      final appState = AppState(
        accountId: 'test',
        username: 'tester',
        token: 'test',
        onExpired: () {},
      );
      await appState.init();
      await tester.pumpWidget(PharmaSafeApp(appState: appState));
      await tester.pumpAndSettle();

      // Home must NOT display saved routine / history banner
      expect(find.text('MY SAVED AM/PM ROUTINE'), findsNothing);

      // Navigate Settings -> History -> Skincare Face Analysis -> full details
      await tester.tap(find.byTooltip('Settings'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('History'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Skincare Face Analysis'));
      await tester.pumpAndSettle();

      expect(find.text('Skincare Analysis Details'), findsOneWidget);
      expect(find.text('Detected Facial Traits'), findsOneWidget);
      expect(find.text('AM Morning Routine'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('PM Evening Routine'),
        250,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('PM Evening Routine'), findsOneWidget);
    },
  );
}
