import 'dart:async';
import 'dart:ui' show PlatformDispatcher;

import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'screens/home_screen.dart';
import 'screens/account_screen.dart';
import 'screens/mode1_screen.dart';
import 'screens/mode2_screen.dart';
import 'screens/mode3_screen.dart';
import 'state/app_state.dart';
import 'theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await AppState.migrateLocalRecords();
  } catch (_) {
    runApp(
      MaterialApp(
        home: Scaffold(
          body: Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text(
                    'Private storage is unavailable. Unlock your device and try again.',
                  ),
                  const SizedBox(height: 16),
                  FilledButton(onPressed: main, child: const Text('Retry')),
                ],
              ),
            ),
          ),
        ),
      ),
    );
    return;
  }
  runApp(const AccountGate());
}

class AccountGate extends StatefulWidget {
  const AccountGate({super.key});
  @override
  State<AccountGate> createState() => _AccountGateState();
}

class _AccountGateState extends State<AccountGate> {
  AppState? active;
  Timer? expiry;
  final _previousFlutter = FlutterError.onError;
  final _previousAsync = PlatformDispatcher.instance.onError;

  @override
  void initState() {
    super.initState();
    FlutterError.onError = (details) {
      unawaited(active?.reportError(framework: true));
      _previousFlutter?.call(details);
    };
    PlatformDispatcher.instance.onError = (error, stack) {
      unawaited(active?.reportError(framework: false));
      return _previousAsync?.call(error, stack) ?? false;
    };
  }

  @override
  void dispose() {
    FlutterError.onError = _previousFlutter;
    PlatformDispatcher.instance.onError = _previousAsync;
    expiry?.cancel();
    super.dispose();
  }

  Future<void> open(Map<String, dynamic> data) async {
    late final AppState next;
    next = AppState(
      accountId: data['account_id'] as String,
      username: data['username'] as String,
      token: data['token'] as String,
      onExpired: () {
        if (mounted && active == next) {
          expiry?.cancel();
          setState(() {
            active = null;
          });
        }
      },
    );
    await next.init();
    if (mounted) {
      setState(() => active = next);
      expiry = Timer(const Duration(hours: 12), next.onExpired);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (active != null) return PharmaSafeApp(appState: active!);
    return MaterialApp(
      title: 'PharmaSafe',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme(),
      darkTheme: AppTheme.darkTheme(),
      home: AccountScreen(onSuccess: open),
    );
  }
}

class PharmaSafeApp extends StatelessWidget {
  const PharmaSafeApp({super.key, required this.appState});

  final AppState appState;

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<AppState>.value(
      value: appState,
      child: Consumer<AppState>(
        builder: (context, state, _) {
          return MaterialApp(
            title: 'PharmaSafe',
            debugShowCheckedModeBanner: false,
            theme: AppTheme.lightTheme(),
            darkTheme: AppTheme.darkTheme(),
            themeMode: state.themeMode,
            home: const PharmaSafeShell(),
          );
        },
      ),
    );
  }
}

class PharmaSafeShell extends StatelessWidget {
  const PharmaSafeShell({super.key});

  static const _screens = [
    HomeScreen(),
    Mode1Screen(),
    Mode2Screen(),
    Mode3Screen(),
  ];

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return PopScope(
      canPop: !state.canGoBackTab,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          state.goBackTab();
        }
      },
      child: Scaffold(
        body: IndexedStack(index: state.activeTabIndex, children: _screens),
      ),
    );
  }
}
