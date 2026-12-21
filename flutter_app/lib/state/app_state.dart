import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show kDebugMode;

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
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
  AppState({
    required this.accountId,
    required this.username,
    required this.token,
    required this.onExpired,
  });
  final String accountId;
  final String username;
  String get _profileKey => 'local_profile_$accountId';
  String? _name;
  String get displayName => _name ?? username;
  Uint8List? _picture;
  Uint8List? get profilePicture => _picture;

  Future<void> saveProfile(String name, Uint8List? picture) {
    final write = _writes.then((_) async {
      if (_deleted) return;
      final clean = name.trim();
      if (clean.characters.length > 50 || (picture?.length ?? 0) > 256 * 1024) {
        throw const FormatException();
      }
      if (clean.isEmpty && picture == null) {
        await _vault.delete(key: _profileKey);
      } else {
        await _vault.write(
          key: _profileKey,
          value: jsonEncode({
            'name': clean,
            if (picture != null) 'picture': base64Encode(picture),
          }),
        );
      }
      _name = clean.isEmpty ? null : clean;
      _picture = picture;
      notifyListeners();
    });
    _writes = write.catchError((Object _) {});
    return write;
  }

  Future<void> changePassword(String current, String replacement) async {
    final client = apiClient;
    try {
      final result = await client.account(
        'change-password',
        password: current,
        newPassword: replacement,
      );
      if (result['changed'] != true) {
        throw const ApiException('Password change was not confirmed.');
      }
      onExpired();
    } finally {
      client.dispose();
    }
  }

  final String token;
  final VoidCallback onExpired;
  String get _kHistory => 'pharmasafe_scan_history_$accountId';
  String get _kSavedRoutine => 'pharmasafe_saved_routine_$accountId';

  static const _vault = FlutterSecureStorage(
    aOptions: AndroidOptions(resetOnError: false),
  );
  bool _saveHistory = true;
  bool get saveHistory => _saveHistory;
  String get _historyPreference => 'history_enabled_$accountId';
  String get _diagnosticKey => 'diagnostics_$accountId';
  bool _diagnostics = false;
  bool _deleted = false;
  bool get diagnostics => _diagnostics;
  DateTime? _lastReport;

  Future<void> setDiagnostics(bool value) async {
    if (_deleted) return;
    await _vault.write(key: _diagnosticKey, value: value.toString());
    _diagnostics = value;
    notifyListeners();
  }

  Future<void> reportError({required bool framework}) async {
    final now = DateTime.now();
    if (!_diagnostics ||
        _deleted ||
        (_lastReport != null &&
            now.difference(_lastReport!) < const Duration(minutes: 5))) {
      return;
    }
    _lastReport = now;
    final client = apiClient;
    try {
      await client.reportError(framework: framework);
    } catch (_) {
      // Never retry or persist error reports.
    } finally {
      client.dispose();
    }
  }

  Future<bool> deleteAccount(String password) async {
    final client = apiClient;
    try {
      final result = await client.account('delete', password: password);
      if (result['deleted'] != true) {
        throw const ApiException('Deletion was not confirmed.');
      }
    } finally {
      client.dispose();
    }
    _deleted = true;
    _diagnostics = false;
    _saveHistory = false;
    await _writes;
    _name = null;
    _picture = null;
    _history = [];
    _savedRoutine = null;
    _pendingFusion = null;
    try {
      await Future.wait([
        for (final key in [
          _kHistory,
          _kSavedRoutine,
          _historyPreference,
          _diagnosticKey,
          _profileKey,
        ])
          _vault.delete(key: key),
      ]);
    } catch (_) {
      return false;
    }
    onExpired();
    return true;
  }

  // Preserve the original account suffix, including unassigned pre-login data.
  static Future<void> migrateLocalRecords() async {
    final prefs = await SharedPreferences.getInstance();
    for (final key in prefs.getKeys()) {
      if (!RegExp(r'^pharmasafe_(scan_history|saved_routine)(_[a-zA-Z0-9-]+)?$')
          .hasMatch(key)) {
        continue;
      }
      final original = prefs.getString(key);
      if (original == null) continue;
      final existing = await _vault.read(key: key);
      if (existing == null) await _vault.write(key: key, value: original);
      if (await _vault.read(key: key) != original) {
        throw StateError('Could not verify private storage.');
      }
      if (!await prefs.remove(key)) throw StateError('Migration incomplete.');
    }
  }

  Future<void> setSaveHistory(bool enabled) async {
    await _vault.write(key: _historyPreference, value: enabled.toString());
    _saveHistory = enabled;
    notifyListeners();
  }

  Future<void> logout() async {
    final client = apiClient;
    onExpired();
    try {
      await client.account('logout');
    } on ApiException {
      // Local sign-out still applies offline. Server tokens expire or rotate on login.
    } finally {
      client.dispose();
    }
  }

  /// Uses USB adb reverse localhost by default; override at build/run time via:
  /// `--dart-define=PHARMASAFE_API_URL=https://your-app.up.railway.app/api/v1`
  static const String defaultBaseUrl = String.fromEnvironment(
    'PHARMASAFE_API_URL',
    defaultValue: kDebugMode ? 'http://127.0.0.1:8000/api/v1' : '',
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

  PharmaSafeApiClient get apiClient => PharmaSafeApiClient(
    baseUrl: defaultBaseUrl,
    apiKey: defaultApiKey,
    token: token,
    onExpired: onExpired,
  );

  Future<void> init() async {
    await migrateLocalRecords();
    _prefs = await SharedPreferences.getInstance();
    _saveHistory = await _vault.read(key: _historyPreference) != 'false';
    _diagnostics = await _vault.read(key: _diagnosticKey) == 'true';
    final profile = await _vault.read(key: _profileKey);
    if (profile != null) {
      try {
        final data = jsonDecode(profile);
        if (data is Map) {
          final name = data['name'];
          final picture = data['picture'];
          if (name is String && name.isNotEmpty) _name = name;
          if (picture is String) _picture = base64Decode(picture);
        }
      } on FormatException {
        // A damaged optional profile must not block sign-in.
      }
    }

    final rawTheme = _prefs?.getString(_kThemeMode);
    _themeMode = switch (rawTheme) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };

    final rawHistory = await _vault.read(key: _kHistory);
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

    final rawRoutine = await _vault.read(key: _kSavedRoutine);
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
          details: {'response': stripLargeImageFields(_savedRoutine!.rawJson!)},
        );
        await _writeHistory(_history);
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

  Future<void> _writeHistory(List<SavedScanRecord> records) async {
    if (records.isEmpty) {
      await _vault.delete(key: _kHistory);
    } else {
      await _vault.write(
        key: _kHistory,
        value: jsonEncode(
          records.map((e) => stripLargeImageFields(e.toJson())).toList(),
        ),
      );
    }
    _history = records;
    notifyListeners();
  }

  // Serialize updates so a pending save cannot restore a deleted entry.
  Future<void> _writes = Future.value();
  Future<void> _updateHistory(List<SavedScanRecord> Function() next) {
    final write = _writes.then((_) => _writeHistory(next()));
    _writes = write.catchError((Object _) {});
    return write;
  }

  Future<void> addHistoryRecord(SavedScanRecord record) async {
    if (!_saveHistory) return;
    await _updateHistory(() => [record, ..._history.take(29)]);
  }

  Future<void> deleteHistoryRecord(String id) =>
      _updateHistory(() => _history.where((e) => e.id != id).toList());

  Future<void> clearHistory() => _updateHistory(() => []);

  Future<void> saveRoutine(Mode3Response response) async {
    if (_deleted) return;
    final raw = response.rawJson;
    if (raw == null) return;
    await _vault.write(
      key: _kSavedRoutine,
      value: jsonEncode(stripLargeImageFields(raw)),
    );
    _savedRoutine = response;
    notifyListeners();
  }

  Future<void> clearSavedRoutine() async {
    await _vault.delete(key: _kSavedRoutine);
    _savedRoutine = null;
    notifyListeners();
  }
}
