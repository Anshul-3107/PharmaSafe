import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../theme/app_theme.dart';
import '../widgets/crystal_avatar.dart';
import '../widgets/glass.dart';

class DisclaimerScreen extends StatefulWidget {
  const DisclaimerScreen({super.key, this.onAccepted});

  // Settings opens this screen in read-only mode.
  final VoidCallback? onAccepted;

  static const _key = 'medical_disclaimer_acknowledged';
  static const _intro =
      'PharmaSafe is an educational prototype. It has not been clinically validated or approved by doctors for diagnosis or treatment.';
  static const _sections = [
    (
      Icons.emergency_outlined,
      'In an emergency',
      'Call your local emergency number immediately. Do not wait for a scan or an app response.',
    ),
    (
      Icons.visibility_outlined,
      'AI can make mistakes',
      'Even a high-confidence result can be wrong. A photo or symptom check cannot confirm or rule out a condition.',
    ),
    (
      Icons.medical_services_outlined,
      'Get professional advice',
      'Ask a qualified healthcare professional about your symptoms and treatment options. Do not delay care because of an app result.',
    ),
    (
      Icons.medication_outlined,
      'Medication safety',
      'Do not start, stop or change a medicine based only on PharmaSafe recommendations.',
    ),
  ];
  static const _agreement =
      'I have read and understood the medical disclaimer.';

  // Compare the exact copy so a wording change automatically requires review.
  static final _version = [
    _intro,
    for (final section in _sections) ...[section.$2, section.$3],
    _agreement,
  ].join('\n');

  static Future<bool> isAcknowledged() async =>
      (await SharedPreferences.getInstance()).get(_key) == _version;

  @override
  State<DisclaimerScreen> createState() => _DisclaimerScreenState();
}

class _DisclaimerScreenState extends State<DisclaimerScreen> {
  bool checked = false, saving = false, failed = false;

  Future<void> accept() async {
    if (!checked || saving || widget.onAccepted == null) return;
    setState(() {
      saving = true;
      failed = false;
    });
    try {
      final prefs = await SharedPreferences.getInstance();
      if (!await prefs.setString(
        DisclaimerScreen._key,
        DisclaimerScreen._version,
      )) {
        await prefs.reload();
        throw StateError('Acknowledgment was not saved.');
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          failed = true;
          saving = false;
        });
      }
      return;
    }
    if (mounted) widget.onAccepted!();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cs = theme.colorScheme;
    final amber = context.pharma.pharmacist;
    final firstUse = widget.onAccepted != null;
    final header = theme.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;
    return Scaffold(
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: header,
        title: Text('Medical Disclaimer', style: TextStyle(color: header)),
      ),
      body: SafeArea(
        top: false,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 580),
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: CrystalAvatar(
                      accent: amber,
                      icon: Icons.shield_outlined,
                    ),
                  ),
                  const SizedBox(height: 12),
                  Text(
                    firstUse ? 'Before you continue' : 'Using PharmaSafe',
                    textAlign: TextAlign.center,
                    style: theme.textTheme.headlineSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    DisclaimerScreen._intro,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodyLarge?.copyWith(height: 1.45),
                  ),
                  const SizedBox(height: 20),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        children: [
                          for (final (i, section)
                              in DisclaimerScreen._sections.indexed) ...[
                            if (i > 0) const Divider(height: 28),
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Icon(
                                  section.$1,
                                  color: i == 0 ? amber : cs.primary,
                                  size: 21,
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        section.$2,
                                        style: theme.textTheme.titleMedium
                                            ?.copyWith(
                                              fontWeight: FontWeight.w700,
                                            ),
                                      ),
                                      const SizedBox(height: 4),
                                      Text(
                                        section.$3,
                                        style: theme.textTheme.bodyMedium
                                            ?.copyWith(height: 1.45),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                  if (firstUse) ...[
                    const SizedBox(height: 12),
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      title: const Text(DisclaimerScreen._agreement),
                      value: checked,
                      onChanged: saving
                          ? null
                          : (value) => setState(() => checked = value ?? false),
                    ),
                    if (failed)
                      Semantics(
                        liveRegion: true,
                        child: Text(
                          'Could not save your acknowledgment. Please try again.',
                          style: TextStyle(color: cs.error),
                        ),
                      ),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: checked && !saving ? accept : null,
                      child: Text(
                        saving ? 'Saving…' : 'I Understand & Continue',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
