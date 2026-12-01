import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'screens/home_screen.dart';
import 'screens/mode1_screen.dart';
import 'screens/mode2_screen.dart';
import 'screens/mode3_screen.dart';
import 'state/app_state.dart';
import 'theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final appState = AppState();
  await appState.init();
  runApp(PharmaSafeApp(appState: appState));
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
          children: _screens,
        ),
      ),
    );
  }
}
