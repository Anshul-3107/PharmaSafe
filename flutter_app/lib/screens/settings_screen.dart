import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme/app_theme.dart';
import 'history_screen.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;
    final historyCount = state.history.length;

    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        children: [
          const _SectionTitle(icon: Icons.palette_rounded, title: 'App Theme'),
          const SizedBox(height: 10),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _ThemeOptionTile(
                    title: 'System Default',
                    icon: Icons.brightness_auto_rounded,
                    selected: state.themeMode == ThemeMode.system,
                    swatchColors: const [
                      Color(0xFFFAF7F2),
                      Color(0xFF0B0A09),
                      Color(0xFF2B7A65),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.system),
                  ),
                  const Divider(height: 18),
                  _ThemeOptionTile(
                    title: 'Light Theme',
                    icon: Icons.light_mode_rounded,
                    selected: state.themeMode == ThemeMode.light,
                    swatchColors: const [
                      Color(0xFFFAF7F2),
                      Color(0xFFFFFFFF),
                      Color(0xFFB85A28),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.light),
                  ),
                  const Divider(height: 18),
                  _ThemeOptionTile(
                    title: 'Dark Theme',
                    icon: Icons.dark_mode_rounded,
                    selected: state.themeMode == ThemeMode.dark,
                    swatchColors: const [
                      Color(0xFF0B0A09),
                      Color(0xFF1B1918),
                      Color(0xFF9B4A68),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.dark),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          Card(
            clipBehavior: Clip.antiAlias,
            child: InkWell(
              onTap: () {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => const HistoryScreen(),
                  ),
                );
              },
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: cs.primary.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(13),
                      ),
                      child: Icon(
                        Icons.history_rounded,
                        color: cs.primary,
                        size: 22,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'History',
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            historyCount == 0
                                ? 'View past symptom checks, skin scans & routines'
                                : '$historyCount saved ${historyCount == 1 ? 'check' : 'checks'} on this device',
                            style: TextStyle(
                              fontSize: 12.5,
                              color: pharma.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    Icon(
                      Icons.chevron_right_rounded,
                      color: pharma.textMuted,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle({required this.icon, required this.title});

  final IconData icon;
  final String title;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, size: 19, color: Theme.of(context).colorScheme.primary),
        const SizedBox(width: 8),
        Text(
          title,
          style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
        ),
      ],
    );
  }
}

class _ThemeOptionTile extends StatelessWidget {
  const _ThemeOptionTile({
    required this.title,
    required this.icon,
    required this.selected,
    required this.swatchColors,
    required this.onTap,
  });

  final String title;
  final IconData icon;
  final bool selected;
  final List<Color> swatchColors;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;

    return InkWell(
      borderRadius: BorderRadius.circular(14),
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 4),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                color: selected
                    ? cs.primary.withValues(alpha: 0.16)
                    : cs.surfaceContainerHigh,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(
                icon,
                color: selected ? cs.primary : pharma.textMuted,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                title,
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: swatchColors
                  .map(
                    (c) => Container(
                      width: 14,
                      height: 14,
                      margin: const EdgeInsets.only(left: 4),
                      decoration: BoxDecoration(
                        color: c,
                        shape: BoxShape.circle,
                        border: Border.all(color: pharma.borderSubtle),
                      ),
                    ),
                  )
                  .toList(),
            ),
            const SizedBox(width: 10),
            Icon(
              selected
                  ? Icons.radio_button_checked_rounded
                  : Icons.radio_button_off_rounded,
              color: selected ? cs.primary : pharma.textMuted,
            ),
          ],
        ),
      ),
    );
  }
}
