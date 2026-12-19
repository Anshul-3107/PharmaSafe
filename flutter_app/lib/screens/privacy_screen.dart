import 'package:flutter/services.dart' show rootBundle;
import 'package:material_ui/material_ui.dart';

class PrivacyButton extends StatelessWidget {
  const PrivacyButton({super.key});

  @override
  Widget build(BuildContext context) => TextButton.icon(
    icon: const Icon(Icons.privacy_tip_outlined),
    label: const Text('Privacy policy'),
    onPressed: () => Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => Scaffold(
          appBar: AppBar(title: const Text('Privacy policy')),
          body: FutureBuilder<String>(
            future: rootBundle.loadString('assets/privacy.md'),
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return const Center(
                  child: Text('Could not load the privacy policy.'),
                );
              }
              if (!snapshot.hasData) {
                return const Center(child: CircularProgressIndicator());
              }
              return ListView(
                padding: const EdgeInsets.all(20),
                children: [
                  for (final part in snapshot.data!.split(
                    RegExp(r'\r?\n\r?\n'),
                  ))
                    Padding(
                      padding: const EdgeInsets.only(bottom: 16),
                      child: SelectableText(
                        part.replaceFirst(RegExp(r'^#+ '), ''),
                        style: part.startsWith('#')
                            ? Theme.of(context).textTheme.titleLarge
                            : null,
                      ),
                    ),
                  const SelectableText(
                    'https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/flutter_app/assets/privacy.md',
                  ),
                ],
              );
            },
          ),
        ),
      ),
    ),
  );
}
