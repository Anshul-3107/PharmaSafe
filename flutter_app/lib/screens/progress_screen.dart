import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../state/app_state.dart';
import '../widgets/pharma_widgets.dart';

typedef Snapshot = ({
  String id,
  DateTime date,
  String version,
  List<Mode3Trait> traits,
});

List<Snapshot> snapshots(List<SavedScanRecord> records) {
  final result = <Snapshot>[];
  for (final r in records) {
    final raw = r.details?['response'];
    final date = DateTime.tryParse(r.createdAtIso);
    if (r.mode != 'mode3' ||
        date == null ||
        raw is! Map ||
        raw['traits'] is! List ||
        raw['model_version'] is! String ||
        raw['status'] == 'retake_required') {
      continue;
    }
    final traits = (raw['traits'] as List)
        .whereType<Map<String, dynamic>>()
        .where((t) => t['probability'] is num)
        .map(Mode3Trait.fromJson)
        .where(
          (t) => t.trait.isNotEmpty && t.probability >= 0 && t.probability <= 1,
        )
        .toList();
    if (traits.isNotEmpty) {
      result.add((
        id: r.id,
        date: date.toLocal(),
        version: raw['model_version'] as String,
        traits: traits,
      ));
    }
  }
  return result..sort((a, b) => b.date.compareTo(a.date));
}

List<Snapshot> comparisonWindow(
  List<Snapshot> history,
  Set<String> excluded,
  int days,
) {
  final selected = history.where((s) => !excluded.contains(s.id));
  final latest = selected.firstOrNull;
  if (latest == null) return [];
  final start = latest.date.subtract(Duration(days: days));
  return selected
      .where((s) => s.version == latest.version && !s.date.isBefore(start))
      .toList();
}

class ProgressScreen extends StatefulWidget {
  const ProgressScreen({super.key});
  @override
  State<ProgressScreen> createState() => _ProgressState();
}

class _ProgressState extends State<ProgressScreen> {
  int days = 7;
  final excluded = <String>{};
  @override
  Widget build(BuildContext context) {
    final history = snapshots(context.watch<AppState>().history);
    final rows = comparisonWindow(history, excluded, days);
    final latest = rows.firstOrNull;
    return SectionScaffold(
      accent: Theme.of(context).colorScheme.primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        title: const Text('Skin progress'),
      ),
      body: ListView(
        padding: sectionInsets(context, 12),
        children: [
          const Text(
            'Compare skincare scans for one person. Use similar lighting, framing and camera settings. Scores show model confidence, not severity or treatment response.',
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            children: [
              for (final d in [7, 14, 30])
                ChoiceChip(
                  label: Text('$d days'),
                  selected: d == days,
                  onSelected: (_) => setState(() => days = d),
                ),
            ],
          ),
          if (history.length > 1)
            ExpansionTile(
              title: const Text('Choose scans for this person'),
              children: [
                for (final r in history)
                  CheckboxListTile(
                    title: Text(formatScanTimestamp(r.date.toIso8601String())),
                    subtitle: Text('Model ${r.version}'),
                    value: !excluded.contains(r.id),
                    onChanged: (checked) => setState(() {
                      if (checked == true) {
                        excluded.remove(r.id);
                      } else {
                        excluded.add(r.id);
                      }
                    }),
                  ),
              ],
            ),
          if (history.isEmpty)
            const Text('Complete a face scan with history enabled to start.'),
          if (history.isNotEmpty && latest == null)
            const Text('Select a scan above to start.'),
          if (latest != null) ...[
            Text(
              '${rows.length} scans through ${formatScanTimestamp(latest.date.toIso8601String())} · Model ${latest.version} only',
            ),
            if (rows.length < 2)
              const Text(
                'Save another scan or choose a longer window to compare scores.',
              ),
            for (final trait in latest.traits)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          trait.displayName,
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        for (final r in rows.reversed)
                          for (final t in r.traits.where(
                            (e) => e.trait == trait.trait,
                          ))
                            Padding(
                              padding: const EdgeInsets.only(top: 8),
                              child: Row(
                                children: [
                                  Text('${r.date.day}/${r.date.month}  '),
                                  Expanded(
                                    child: LinearProgressIndicator(
                                      value: t.probability,
                                    ),
                                  ),
                                  Text('  ${(t.probability * 100).round()}%'),
                                ],
                              ),
                            ),
                      ],
                    ),
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}
