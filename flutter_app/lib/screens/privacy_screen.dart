import 'package:material_ui/material_ui.dart';

import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';

class PrivacyButton extends StatelessWidget {
  const PrivacyButton({super.key});

  @override
  Widget build(BuildContext context) => TextButton.icon(
    icon: const Icon(Icons.privacy_tip_outlined),
    label: const Text('Privacy policy'),
    onPressed: () => Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => const PrivacyScreen())),
  );
}

class PrivacyScreen extends StatefulWidget {
  const PrivacyScreen({super.key});
  @override
  State<PrivacyScreen> createState() => _PrivacyScreenState();
}

class _PrivacyScreenState extends State<PrivacyScreen> {
  late final Future<String> policy = DefaultAssetBundle.of(context)
      .loadString('assets/privacy.md');

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final foreground = colors.brightness == Brightness.dark
        ? Colors.white
        : colors.onSurface;
    return SectionScaffold(
      accent: context.pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: foreground,
        title: Text('Privacy Policy', style: TextStyle(color: foreground)),
      ),
      body: FutureBuilder<String>(
        future: policy,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            return const Center(
              child: Text('Could not load the privacy policy.'),
            );
          }
          if (!snapshot.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final blocks = snapshot.requireData
              .replaceAll('\r\n', '\n')
              .trim()
              .split(RegExp(r'\n## '));
          final intro = blocks.first
              .replaceFirst(RegExp(r'^# [^\n]*\n+'), '')
              .split('\n\n');
          final style = Theme.of(context).textTheme.bodyMedium
              ?.copyWith(height: 1.55);
          return ListView(
            padding: sectionInsets(context, 12),
            children: [
              Text(
                intro.first,
                style: Theme.of(context).textTheme.labelLarge
                    ?.copyWith(color: context.pharma.textMuted),
              ),
              const SizedBox(height: 10),
              SelectableText(intro.skip(1).join('\n\n'), style: style),
              const SizedBox(height: 20),
              for (final block in blocks.skip(1))
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Card(
                    clipBehavior: Clip.antiAlias,
                    child: ExpansionTile(
                      key: PageStorageKey(block.split('\n').first),
                      shape: const Border(),
                      collapsedShape: const Border(),
                      title: Text(
                        block.split('\n').first,
                        style: Theme.of(context).textTheme.titleSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 18),
                      expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        SelectableText(
                          block.substring(block.indexOf('\n') + 1).trim(),
                          key: const PageStorageKey('policy-text'),
                          style: style,
                        ),
                      ],
                    ),
                  ),
                ),
              const SizedBox(height: 8),
              Text(
                'Public policy link',
                style: Theme.of(context).textTheme.labelLarge,
              ),
              const SizedBox(height: 6),
              const SelectableText(
                'https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/flutter_app/assets/privacy.md',
              ),
            ],
          );
        },
      ),
    );
  }
}
