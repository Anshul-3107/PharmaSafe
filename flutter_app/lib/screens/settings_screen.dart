import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';
import 'history_screen.dart';
import 'account_management_screen.dart';
import 'privacy_screen.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;
    final historyCount = state.history.length;
    final headerColor = cs.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;

    return SectionScaffold(
      accent: pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: headerColor,
        title: Text('Settings', style: TextStyle(color: headerColor)),
      ),
      body: ListView(
        padding: sectionInsets(context, 8),
        children: [
          _SettingsLink(
            icon: Icons.account_circle_outlined,
            accent: pharma.mode1Primary,
            picture: state.profilePicture,
            title: 'Account Management',
            subtitle: state.displayName,
            page: const AccountManagementScreen(),
          ),
          const SizedBox(height: 12),
          _SettingsLink(
            icon: Icons.palette_rounded,
            accent: cs.brightness == Brightness.dark
                ? const Color(0xFFCAB5FF)
                : const Color(0xFF6841A5),
            title: 'App Theme',
            subtitle: switch (state.themeMode) {
              ThemeMode.system => 'System Default',
              ThemeMode.light => 'Light Theme',
              ThemeMode.dark => 'Dark Theme',
            },
            page: const _AppThemeScreen(),
          ),
          const SizedBox(height: 12),
          _SettingsLink(
            icon: Icons.history_rounded,
            accent: pharma.pharmacist,
            title: 'History',
            subtitle: historyCount == 0
                ? 'View past symptom checks, skin scans & routines'
                : '$historyCount saved ${historyCount == 1 ? 'check' : 'checks'} on this device',
            page: const HistoryScreen(),
          ),
          const SizedBox(height: 12),
          _SettingsLink(
            icon: Icons.lock_outline,
            accent: pharma.mode2Primary,
            title: 'Privacy',
            subtitle: 'Manage scan history, saved data and error reporting',
            page: const _PrivacyControlsScreen(),
          ),
          const SizedBox(height: 12),
          _SettingsLink(
            icon: Icons.privacy_tip_outlined,
            accent: pharma.mode3Primary,
            title: 'Privacy Policy',
            subtitle: 'How we use your photos, protect your data and handle deletion requests',
            page: const PrivacyScreen(),
          ),
        ],
      ),
    );
  }
}

class _AppThemeScreen extends StatelessWidget {
  const _AppThemeScreen();

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;
    final headerColor = cs.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;

    return SectionScaffold(
      accent: pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: headerColor,
        title: Text('App Theme', style: TextStyle(color: headerColor)),
      ),
      body: ListView(
        padding: sectionInsets(context, 8),
        children: [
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
                      Color(0xFFF7F7F7),
                      Color(0xFF101010),
                      Color(0xFF86DCCA),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.system),
                  ),
                  const Divider(height: 18),
                  _ThemeOptionTile(
                    title: 'Light Theme',
                    icon: Icons.light_mode_rounded,
                    selected: state.themeMode == ThemeMode.light,
                    swatchColors: const [
                      Color(0xFFF7F7F7),
                      Color(0xFFFFFFFF),
                      Color(0xFF385D87),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.light),
                  ),
                  const Divider(height: 18),
                  _ThemeOptionTile(
                    title: 'Dark Theme',
                    icon: Icons.dark_mode_rounded,
                    selected: state.themeMode == ThemeMode.dark,
                    swatchColors: const [
                      Color(0xFF101010),
                      Color(0xFF1C1C1C),
                      Color(0xFFEAB0CC),
                    ],
                    onTap: () => state.setThemeMode(ThemeMode.dark),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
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

    final accent = switch (icon) {
      Icons.light_mode_rounded =>
        cs.brightness == Brightness.dark
            ? const Color(0xFFFFCC78)
            : const Color(0xFFA45B08),
      Icons.dark_mode_rounded =>
        cs.brightness == Brightness.dark
            ? const Color(0xFFC8B7FF)
            : const Color(0xFF654DA1),
      _ => cs.primary,
    };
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
                color: accent.withValues(alpha: selected ? .22 : .11),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: accent),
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
              color: accent,
            ),
          ],
        ),
      ),
    );
  }
}

class _CrystalAvatar extends StatelessWidget {
  const _CrystalAvatar({
    required this.accent,
    required this.icon,
    this.picture,
  });

  final Color accent;
  final IconData icon;
  final Uint8List? picture;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final contrast = MediaQuery.highContrastOf(context);
    final radius = BorderRadius.circular(13);
    return Container(
      width: 44,
      height: 44,
      decoration: BoxDecoration(
        borderRadius: radius,
        color: contrast ? Theme.of(context).colorScheme.surface : null,
        gradient: contrast
            ? null
            : LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                stops: const [0, .42, .72, 1],
                colors: [
                  accent.withValues(alpha: .19),
                  accent.withValues(alpha: .10),
                  accent.withValues(alpha: .13),
                  accent.withValues(alpha: .20),
                ],
              ),
      ),
      foregroundDecoration: BoxDecoration(
        borderRadius: radius,
        border: Border.all(
          color: contrast ? accent : accent.withValues(alpha: .18),
        ),
      ),
      child: ClipRRect(
        borderRadius: radius,
        child: picture != null
            ? Image.memory(picture!, fit: BoxFit.cover)
            : Stack(
                alignment: Alignment.center,
                children: [
                  if (!contrast)
                    Positioned(
                      top: -13,
                      left: -9,
                      right: -3,
                      height: 30,
                      child: Transform.rotate(
                        angle: -.18,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(30),
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [
                                Colors.white.withValues(
                                  alpha: dark ? .14 : .38,
                                ),
                                Colors.white.withValues(
                                  alpha: dark ? .02 : .10,
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  Icon(icon, color: accent, size: 22),
                ],
              ),
      ),
    );
  }
}

class _SettingsLink extends StatelessWidget {
  const _SettingsLink({
    required this.icon,
    required this.accent,
    required this.title,
    required this.subtitle,
    required this.page,
    this.picture,
  });
  final IconData icon;
  final String title, subtitle;
  final Widget page;
  final Color accent;
  final Uint8List? picture;
  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () {
          Navigator.of(context)
              .push(MaterialPageRoute<void>(builder: (_) => page));
        },
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              _CrystalAvatar(accent: accent, icon: icon, picture: picture),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      subtitle,
                      style: TextStyle(fontSize: 12.5, color: pharma.textMuted),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Icon(Icons.chevron_right_rounded, color: pharma.textMuted),
            ],
          ),
        ),
      ),
    );
  }
}

class _PrivacyControlsScreen extends StatelessWidget {
  const _PrivacyControlsScreen();

  void _storageError(BuildContext context) {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Could not update private storage. Please retry.'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;
    final headerColor = cs.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;

    return SectionScaffold(
      accent: pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: headerColor,
        title: Text('Privacy', style: TextStyle(color: headerColor)),
      ),
      body: ListView(
        padding: sectionInsets(context, 8),
        children: [
          Card(
            child: Column(
              children: [
                SwitchListTile.adaptive(
                  title: const Text('Share app error reports'),
                  subtitle: const Text(
                    'Send only the error category to PharmaSafe while signed in. No photos, answers or error messages.',
                  ),
                  value: state.diagnostics,
                  onChanged: (enabled) async {
                    try {
                      await state.setDiagnostics(enabled);
                    } catch (_) {
                      if (context.mounted) _storageError(context);
                    }
                  },
                ),
                const Divider(height: 1),
                SwitchListTile.adaptive(
                  title: const Text('Save scan history'),
                  subtitle: const Text(
                    'Keep up to 30 checks for this account on this device. Turning this off keeps older checks.',
                  ),
                  value: state.saveHistory,
                  onChanged: (enabled) async {
                    try {
                      await state.setSaveHistory(enabled);
                    } catch (_) {
                      if (context.mounted) _storageError(context);
                    }
                  },
                ),
                const Divider(height: 1),
                const ListTile(
                  title: Text('Photos and results'),
                  subtitle: Text(
                    'Photos go to the server for analysis. History and saved routines are encrypted on this device and exclude photos. You can still save a routine manually.',
                  ),
                ),
                ListTile(
                  leading: Icon(Icons.delete_outline, color: cs.error),
                  title: Text(
                    'Clear saved data',
                    style: TextStyle(color: cs.error),
                  ),
                  onTap: () async {
                    final confirmed = await showDialog<bool>(
                      context: context,
                      builder: (dialog) => AlertDialog(
                        title: const Text('Clear saved data?'),
                        content: const Text(
                          'This deletes your scan history and saved routine on this device. Your account and gallery photos are kept.',
                        ),
                        actions: [
                          TextButton(
                            onPressed: () => Navigator.pop(dialog, false),
                            child: const Text('Cancel'),
                          ),
                          TextButton(
                            onPressed: () => Navigator.pop(dialog, true),
                            child: const Text('Delete'),
                          ),
                        ],
                      ),
                    );
                    if (confirmed != true || !context.mounted) return;
                    try {
                      await state.clearHistory();
                      await state.clearSavedRoutine();
                      if (context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Saved data cleared.')),
                        );
                      }
                    } catch (_) {
                      if (context.mounted) _storageError(context);
                    }
                  },
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
