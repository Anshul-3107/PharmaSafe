import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/triage_models.dart';
import '../services/api_client.dart';

class PendingFusionContext {
  const PendingFusionContext({
    required this.symptomText,
    required this.symptomChips,
    required this.bodyPart,
    this.durationDays,
    required this.reportedRedFlags,
    required this.pregnantOrNursing,
  });

  final String symptomText;
  final List<String> symptomChips;
  final String bodyPart;
  final double? durationDays;
  final List<String> reportedRedFlags;
  final bool pregnantOrNursing;

  bool get hasAnySymptom =>
      symptomText.trim().isNotEmpty || symptomChips.isNotEmpty;
}

class AppState extends ChangeNotifier {
  static const _kThemeMode = 'pharmasafe_theme_mode';
  static const _kHistory = 'pharmasafe_scan_history';
  static const _kSavedRoutine = 'pharmasafe_saved_routine';

  /// Uses USB adb reverse localhost by default; override at build/run time via:
  /// `--dart-define=PHARMASAFE_API_URL=https://your-app.up.railway.app/api/v1`
  static const String defaultBaseUrl = String.fromEnvironment(
    'PHARMASAFE_API_URL',
    defaultValue: 'http://127.0.0.1:8000/api/v1',
  );
  static const String defaultApiKey = String.fromEnvironment(
    'PHARMASAFE_API_KEY',
    defaultValue: '',
  );

  SharedPreferences? _prefs;

  ThemeMode _themeMode = ThemeMode.system;
  int _activeTabIndex = 0;
  final List<int> _tabHistory = [0];

  CatalogResponse _catalog = CatalogResponse.fallback;
  List<SavedScanRecord> _history = [];
  Mode3Response? _savedRoutine;
  PendingFusionContext? _pendingFusion;

  ThemeMode get themeMode => _themeMode;
  String get baseUrl => defaultBaseUrl;
  int get activeTabIndex => _activeTabIndex;
  bool get canGoBackTab => _tabHistory.length > 1 || _activeTabIndex != 0;
  CatalogResponse get catalog => _catalog;
  List<SavedScanRecord> get history => List.unmodifiable(_history);
  Mode3Response? get savedRoutine => _savedRoutine;
  PendingFusionContext? get pendingFusion => _pendingFusion;

  PharmaSafeApiClient get apiClient =>
      PharmaSafeApiClient(baseUrl: defaultBaseUrl, apiKey: defaultApiKey);

  Future<void> init() async {
    _prefs = await SharedPreferences.getInstance();

    final rawTheme = _prefs?.getString(_kThemeMode);
    _themeMode = switch (rawTheme) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };

    final rawHistory = _prefs?.getString(_kHistory);
    if (rawHistory != null && rawHistory.isNotEmpty) {
      try {
        final decoded = jsonDecode(rawHistory) as List<dynamic>;
        _history = decoded
            .whereType<Map<String, dynamic>>()
            .map(SavedScanRecord.fromJson)
            .toList();
      } catch (_) {
        _history = [];
      }
    }

    final rawRoutine = _prefs?.getString(_kSavedRoutine);
    if (rawRoutine != null && rawRoutine.isNotEmpty) {
      try {
        final decoded = jsonDecode(rawRoutine) as Map<String, dynamic>;
        _savedRoutine = Mode3Response.fromJson(decoded);
      } catch (_) {
        _savedRoutine = null;
      }
    }

    // Backfill the latest saved skincare history entry if it was recorded
    // before full details were persisted in scan history.
    if (_savedRoutine?.rawJson != null && _history.isNotEmpty) {
      final idx = _history.indexWhere((r) => r.mode == 'mode3');
      if (idx != -1 && _history[idx].details == null) {
        final r = _history[idx];
        _history[idx] = SavedScanRecord(
          id: r.id,
          mode: r.mode,
          title: r.title,
          urgency: r.urgency,
          summary: r.summary,
          createdAtIso: r.createdAtIso,
          details: {
            'response': stripLargeImageFields(_savedRoutine!.rawJson!),
          },
        );
        await _prefs?.setString(
          _kHistory,
          jsonEncode(_history.map((e) => e.toJson()).toList()),
        );
      }
    }

    notifyListeners();
    refreshCatalogSilently();
  }

  void setTab(int index) {
    if (_activeTabIndex == index) return;
    if (index == 0) {
      _tabHistory
        ..clear()
        ..add(0);
    } else {
      _tabHistory.remove(index);
      _tabHistory.add(index);
    }
    _activeTabIndex = index;
    notifyListeners();
  }

  bool goBackTab() {
    if (_tabHistory.length > 1) {
      _tabHistory.removeLast();
      _activeTabIndex = _tabHistory.last;
      notifyListeners();
      return true;
    }
    if (_activeTabIndex != 0) {
      _tabHistory
        ..clear()
        ..add(0);
      _activeTabIndex = 0;
      notifyListeners();
      return true;
    }
    return false;
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    _themeMode = mode;
    notifyListeners();
    await _prefs?.setString(_kThemeMode, switch (mode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      ThemeMode.system => 'system',
    });
  }

  Future<void> refreshCatalogSilently() async {
    final client = apiClient;
    try {
      _catalog = await client.fetchCatalog();
      notifyListeners();
    } catch (_) {
      // Keep built-in fallback catalog if offline
    } finally {
      client.dispose();
    }
  }

  void handoffSymptomsToMode2Fusion(PendingFusionContext context) {
    _pendingFusion = context;
    setTab(2);
  }

  void clearPendingFusion() {
    if (_pendingFusion == null) return;
    _pendingFusion = null;
    notifyListeners();
  }

  Future<void> addHistoryRecord(SavedScanRecord record) async {
    _history.insert(0, record);
    if (_history.length > 30) {
      _history = _history.sublist(0, 30);
    }
    notifyListeners();
    await _prefs?.setString(
      _kHistory,
      jsonEncode(_history.map((e) => e.toJson()).toList()),
    );
  }

  Future<void> deleteHistoryRecord(String id) async {
    _history.removeWhere((e) => e.id == id);
    notifyListeners();
    if (_history.isEmpty) {
      await _prefs?.remove(_kHistory);
    } else {
      await _prefs?.setString(
        _kHistory,
        jsonEncode(_history.map((e) => e.toJson()).toList()),
      );
    }
  }

  Future<void> clearHistory() async {
    _history = [];
    notifyListeners();
    await _prefs?.remove(_kHistory);
  }

  Future<void> saveRoutine(Mode3Response response) async {
    _savedRoutine = response;
    notifyListeners();
    if (response.rawJson != null) {
      final compact = Map<String, dynamic>.from(response.rawJson!);
      compact.remove('gradcam_overlay_png_base64');
      await _prefs?.setString(_kSavedRoutine, jsonEncode(compact));
    }
  }

  Future<void> clearSavedRoutine() async {
    _savedRoutine = null;
    notifyListeners();
    await _prefs?.remove(_kSavedRoutine);
  }
}
