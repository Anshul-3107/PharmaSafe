import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';
import 'history_detail_screen.dart';
import 'progress_screen.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  String _filter = 'All';

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final headerColor = cs.brightness == Brightness.dark
        ? Colors.white
        : cs.onSurface;
    final pharma = context.pharma;

    final records = state.history.where(
      (record) => switch (_filter) {
        'Symptoms' => record.mode == 'mode1',
        'Skin scans' => record.mode == 'mode2' || record.mode == 'fusion',
        'Skincare' => record.mode == 'mode3',
        _ => true,
      },
    );
    return SectionScaffold(
      accent: pharma.mode2Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        foregroundColor: headerColor,
        title: Text('Scan History', style: TextStyle(color: headerColor)),
        actions: [
          if (state.history.isNotEmpty)
            TextButton.icon(
              onPressed: () async {
                await state.clearHistory();
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Scan history cleared.')),
                );
              },
              icon: const Icon(Icons.delete_sweep_rounded, size: 18),
              label: const Text('Clear All'),
            ),
        ],
      ),
      body: ListView(
        padding: sectionInsets(context, 8),
        children: [
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(
              'Saved on this device. Tap a check to see the details.',
              style: TextStyle(fontSize: 13, color: pharma.textMuted),
            ),
          ),
          ListTile(
            leading: const Icon(Icons.insights_rounded),
            title: const Text('Skin progress'),
            subtitle: const Text('Compare saved skincare scores'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const ProgressScreen()),
            ),
          ),
          if (state.history.isNotEmpty) ...[
            Wrap(
              spacing: 6,
              runSpacing: 4,
              children: [
                for (final label in [
                  'All',
                  'Skin scans',
                  'Symptoms',
                  'Skincare',
                ])
                  ChoiceChip(
                    label: Text(label),
                    selectedColor: switch (label) {
                      'Symptoms' => pharma.mode1Primary,
                      'Skincare' => pharma.mode3Primary,
                      _ => pharma.mode2Primary,
                    }.withValues(alpha: .24),
                    selected: _filter == label,
                    showCheckmark: false,
                    onSelected: (_) => setState(() => _filter = label),
                  ),
              ],
            ),
            const SizedBox(height: 16),
          ],
          if (state.history.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(18),
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: cs.surfaceContainerHigh,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Icon(
                        Icons.shield_outlined,
                        color: pharma.textMuted,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'No saved checks yet. Your symptom checks, skin scans, and skincare analyses will appear here.',
                        style: TextStyle(
                          fontSize: 13.5,
                          height: 1.4,
                          color: pharma.textMuted,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            )
          else if (records.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 32),
              child: Center(child: Text('No checks in this category yet.')),
            )
          else
            ...records.map((item) => _HistoryListCard(record: item)),
        ],
      ),
    );
  }
}

class _HistoryListCard extends StatelessWidget {
  const _HistoryListCard({required this.record});

  final SavedScanRecord record;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final badgeColor = switch (record.mode) {
      'mode2' || 'fusion' => pharma.mode2Primary,
      'mode3' => pharma.mode3Primary,
      _ => pharma.mode1Primary,
    };
    final modeLabel = switch (record.mode) {
      'mode2' => 'Skin Scan',
      'fusion' => 'Combined Scan',
      'mode3' => 'Skincare Studio',
      _ => 'Symptom Check',
    };
    final urgColor = urgencyColorFor(context, record.urgency);
    final timeLabel = formatScanTimestamp(record.createdAtIso);

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        color: Color.alphaBlend(
          badgeColor.withValues(alpha: .055),
          pharma.surfaceElevated,
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () {
            Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => HistoryDetailScreen(record: record),
              ),
            );
          },
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    color: badgeColor.withValues(alpha: 0.16),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(
                    switch (record.mode) {
                      'mode2' || 'fusion' => Icons.document_scanner_rounded,
                      'mode3' => Icons.face_retouching_natural_rounded,
                      _ => Icons.fact_check_rounded,
                    },
                    color: badgeColor,
                    size: 21,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text.rich(
                        TextSpan(
                          children: [
                            WidgetSpan(
                              alignment: PlaceholderAlignment.middle,
                              child: Padding(
                                padding: const EdgeInsets.only(right: 6),
                                child: Container(
                                  width: 8,
                                  height: 8,
                                  decoration: BoxDecoration(
                                    color: urgColor,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                              ),
                            ),
                            TextSpan(
                              text: modeLabel,
                              style: TextStyle(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w700,
                                color: badgeColor,
                              ),
                            ),
                            if (timeLabel.isNotEmpty)
                              TextSpan(
                                text: ' • $timeLabel',
                                style: TextStyle(
                                  fontSize: 11.5,
                                  color: pharma.textMuted,
                                ),
                              ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        record.title,
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      if (record.summary.isNotEmpty) ...[
                        const SizedBox(height: 2),
                        Text(
                          record.summary,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 12.5,
                            color: pharma.textMuted,
                          ),
                        ),
                      ],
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
    );
  }
}
