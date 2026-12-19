import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';
import 'history_screen.dart';
import 'privacy_screen.dart';
import '../services/api_client.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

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
                    Icon(Icons.chevron_right_rounded, color: pharma.textMuted),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 20),
          const _SectionTitle(icon: Icons.lock_outline, title: 'Privacy'),
          const SizedBox(height: 10),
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
                const PrivacyButton(),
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
          const SizedBox(height: 20),
          Card(
            child: ListTile(
              leading: Icon(Icons.account_circle_outlined, color: cs.primary),
              title: Text(state.username, overflow: TextOverflow.ellipsis),
              trailing: TextButton.icon(
                style: TextButton.styleFrom(foregroundColor: cs.error),
                onPressed: state.logout,
                icon: const Icon(Icons.logout_rounded, size: 18),
                label: const Text('Sign out'),
              ),
            ),
          ),
          TextButton.icon(
            style: TextButton.styleFrom(foregroundColor: cs.error),
            icon: const Icon(Icons.person_remove_outlined),
            label: const Text('Delete account'),
            onPressed: () => showDialog<void>(
              context: context,
              barrierDismissible: false,
              builder: (_) => _DeleteAccount(state),
            ),
          ),
        ],
      ),
    );
  }
}

class _DeleteAccount extends StatefulWidget {
  const _DeleteAccount(this.account);
  final AppState account;
  @override
  State<_DeleteAccount> createState() => _DeleteAccountState();
}

class _DeleteAccountState extends State<_DeleteAccount> {
  final password = TextEditingController();
  bool busy = false;
  String? error;

  @override
  void dispose() {
    password.dispose();
    super.dispose();
  }

  Future<void> remove() async {
    if (busy) return;
    if (password.text.isEmpty) {
      setState(() => error = 'Enter your current password.');
      return;
    }
    setState(() {
      error = null;
      busy = true;
    });
    try {
      final cleared = await widget.account.deleteAccount(password.text);
      if (!cleared && mounted) {
        password.clear();
        setState(
          () => error = 'Account deleted. Clear PharmaSafe storage in Android Settings to remove remaining local data.',
        );
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      password.clear();
      setState(() {
        busy = false;
        error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !busy,
    child: AlertDialog(
      scrollable: true,
      title: const Text('Permanently delete account?'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            'This removes the account for ${widget.account.username}, its session, and saved scans and routines on this device. Other devices and exported PDFs are unaffected. This cannot be undone.',
          ),
          const SizedBox(height: 12),
          TextField(
            controller: password,
            enabled: !busy,
            obscureText: true,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(labelText: 'Current password'),
          ),
          if (error != null)
            Text(
              error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
        ],
      ),
      actions: [
        if (busy && error != null)
          TextButton(
            onPressed: widget.account.onExpired,
            child: const Text('Sign out'),
          )
        else ...[
          TextButton(
            onPressed: busy ? null : () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: busy ? null : remove,
            style: TextButton.styleFrom(
              foregroundColor: Theme.of(context).colorScheme.error,
            ),
            child: Text(busy ? 'Deleting…' : 'Delete permanently'),
          ),
        ],
      ],
    ),
  );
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
