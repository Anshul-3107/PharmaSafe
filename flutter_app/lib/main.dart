import 'dart:async';
import 'dart:ui' show PlatformDispatcher;

import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'screens/home_screen.dart';
import 'screens/splash_screen.dart';
import 'screens/account_screen.dart';
import 'screens/disclaimer_screen.dart';
import 'screens/mode1_screen.dart';
import 'screens/mode2_screen.dart';
import 'screens/mode3_screen.dart';
import 'state/app_state.dart';
import 'theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const AccountGate());
}

class AccountGate extends StatefulWidget {
  const AccountGate({super.key});
  @override
  State<AccountGate> createState() => _AccountGateState();
}

class _AccountGateState extends State<AccountGate> {
  AppState? active;
  bool ready = false;
  bool acknowledged = false;

  Future<void> initialize() async {
    await AppState.migrateLocalRecords();
    acknowledged = await DisclaimerScreen.isAcknowledged();
  }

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
      home: !ready
          ? SplashScreen(
              initialize: initialize,
              onReady: () => setState(() => ready = true),
            )
          : acknowledged
          ? AccountScreen(onSuccess: open)
          : DisclaimerScreen(
              onAccepted: () => setState(() => acknowledged = true),
            ),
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
        body: IndexedStack(
          index: state.activeTabIndex,
          children: [
            for (final (i, screen) in _screens.indexed)
              TickerMode(
                enabled: i == state.activeTabIndex,
                child: AnimatedSlide(
                  offset: i == state.activeTabIndex
                      ? Offset.zero
                      : const Offset(0, .015),
                  curve: Curves.easeOutCubic,
                  duration:
                      i != state.activeTabIndex ||
                          MediaQuery.disableAnimationsOf(context)
                      ? Duration.zero
                      : const Duration(milliseconds: 200),
                  child: screen,
                ),
              ),
          ],
        ),
      ),
    );
  }
}
