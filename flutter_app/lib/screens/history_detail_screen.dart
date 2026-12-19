import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';
import '../services/report_export.dart';

class HistoryDetailScreen extends StatelessWidget {
  const HistoryDetailScreen({super.key, required this.record});

  final SavedScanRecord record;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;
    final badgeColor = switch (record.mode) {
      'mode2' || 'fusion' => pharma.mode2Primary,
      'mode3' => pharma.mode3Primary,
      _ => pharma.mode1Primary,
    };
    final modeTitle = switch (record.mode) {
      'mode2' => 'Skin Scan Details',
      'fusion' => 'Combined Scan Details',
      'mode3' => 'Skincare Analysis Details',
      _ => 'Symptom Check Details',
    };
    final modeLabel = switch (record.mode) {
      'mode2' => 'Skin & Wound Scan',
      'fusion' => 'Combined Photo & Symptoms',
      'mode3' => 'Skincare Studio',
      _ => 'Symptom Check',
    };
    final modeIcon = switch (record.mode) {
      'mode2' || 'fusion' => Icons.document_scanner_rounded,
      'mode3' => Icons.face_retouching_natural_rounded,
      _ => Icons.fact_check_rounded,
    };
    final timeLabel = formatScanTimestamp(record.createdAtIso);

    final details = record.details;
    final rawInputsObj = details?['inputs'];
    final rawResponseObj = details?['response'];
    final rawInputs = rawInputsObj is Map
        ? Map<String, dynamic>.from(rawInputsObj)
        : null;
    final rawResponse = rawResponseObj is Map
        ? Map<String, dynamic>.from(rawResponseObj)
        : null;

    return SectionScaffold(
      accent: badgeColor,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        title: Text(modeTitle),
        actions: [
          if (Theme.of(context).platform == TargetPlatform.android)
            IconButton(
              tooltip: 'Export PDF',
              icon: const Icon(Icons.picture_as_pdf_outlined),
              onPressed: () => exportReport(context, record),
            ),
          IconButton(
            tooltip: 'Delete check',
            icon: const Icon(Icons.delete_outline_rounded),
            onPressed: () async {
              await context.read<AppState>().deleteHistoryRecord(record.id);
              if (!context.mounted) return;
              Navigator.of(context).pop();
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(content: Text('History entry deleted.')),
              );
            },
          ),
        ],
      ),
      body: ListView(
        padding: sectionInsets(context, 8),
        children: [
          // Header Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          color: badgeColor.withValues(alpha: 0.16),
                          borderRadius: BorderRadius.circular(13),
                        ),
                        child: Icon(modeIcon, color: badgeColor, size: 22),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              modeLabel,
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w800,
                                color: badgeColor,
                              ),
                            ),
                            if (timeLabel.isNotEmpty) ...[
                              const SizedBox(height: 2),
                              Text(
                                timeLabel,
                                style: TextStyle(
                                  fontSize: 12.5,
                                  color: pharma.textMuted,
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(
                    record.title,
                    style: TextStyle(
                      fontSize: 18.5,
                      fontWeight: FontWeight.w800,
                      color: cs.onSurface,
                    ),
                  ),
                  if (record.summary.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(
                      record.summary,
                      style: TextStyle(
                        fontSize: 13.5,
                        height: 1.4,
                        color: pharma.textMuted,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),

          if (rawInputs != null && rawInputs.isNotEmpty) ...[
            const SizedBox(height: 12),
            _RecordedInputsCard(inputs: rawInputs, accentColor: badgeColor),
          ],

          const SizedBox(height: 12),
          if (rawResponse != null && rawResponse.isNotEmpty)
            ..._buildFullResponseSections(
              context,
              record.mode,
              rawResponse,
              badgeColor,
            )
          else
            _LegacySummaryFallbackCard(record: record),
        ],
      ),
    );
  }

  List<Widget> _buildFullResponseSections(
    BuildContext context,
    String mode,
    Map<String, dynamic> responseJson,
    Color accentColor,
  ) {
    if (mode == 'mode3') {
      final resp = Mode3Response.fromJson(responseJson);
      return [
        if (resp.traits.isNotEmpty) ...[
          SkincareTraitsCard(
            traits: resp.traits,
            activeGradcamTrait: resp.gradcamTrait,
          ),
          const SizedBox(height: 12),
        ],
        if (resp.routine != null)
          SkincareRoutineCardsView(routine: resp.routine!)
        else
          const PharmaDisclaimerFooter(),
      ];
    }

    if (mode == 'fusion') {
      final fusionResp = FusionResponse.fromJson(responseJson);
      final m2 = fusionResp.mode2;
      return [
        UrgencyBannerCard(triage: m2.triage, status: m2.status),
        const SizedBox(height: 12),
        if (fusionResp.fusion != null) ...[
          FusionComparisonCard(fusion: fusionResp.fusion!),
          const SizedBox(height: 12),
        ],
        if (m2.top3Differential.isNotEmpty) ...[
          DifferentialProbCard(
            title: 'Visual AI Top-3 Differential',
            items: m2.top3Differential,
            accentColor: accentColor,
          ),
          const SizedBox(height: 12),
        ],
        if (fusionResp.mode1.top3Differential.isNotEmpty) ...[
          DifferentialProbCard(
            title: 'Symptom Top-3 Differential',
            items: fusionResp.mode1.top3Differential,
            accentColor: context.pharma.mode1Primary,
          ),
          const SizedBox(height: 12),
        ],
        if (m2.quality.width > 0) ...[
          _ImageQualitySummaryCard(quality: m2.quality),
          const SizedBox(height: 12),
        ],
        TriageGuidanceCards(triage: m2.triage),
      ];
    }

    if (mode == 'mode2') {
      final m2 = Mode2Response.fromJson(responseJson);
      return [
        UrgencyBannerCard(triage: m2.triage, status: m2.status),
        const SizedBox(height: 12),
        if (m2.top3Differential.isNotEmpty) ...[
          DifferentialProbCard(
            title: 'Visual AI Top-3 Differential',
            items: m2.top3Differential,
            accentColor: accentColor,
          ),
          const SizedBox(height: 12),
        ],
        if (m2.quality.width > 0) ...[
          _ImageQualitySummaryCard(quality: m2.quality),
          const SizedBox(height: 12),
        ],
        TriageGuidanceCards(triage: m2.triage),
      ];
    }

    // mode1
    final m1 = Mode1Response.fromJson(responseJson);
    return [
      if (m1.triage != null) ...[
        UrgencyBannerCard(triage: m1.triage!, status: m1.status),
        const SizedBox(height: 12),
      ],
      if (m1.top3Differential.isNotEmpty) ...[
        DifferentialProbCard(
          title: 'Top-3 Symptom Differential',
          items: m1.top3Differential,
          accentColor: accentColor,
        ),
        const SizedBox(height: 12),
      ],
      if (m1.triage != null)
        TriageGuidanceCards(triage: m1.triage!)
      else
        const PharmaDisclaimerFooter(),
    ];
  }
}

class _RecordedInputsCard extends StatelessWidget {
  const _RecordedInputsCard({required this.inputs, required this.accentColor});

  final Map<String, dynamic> inputs;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final symptomChips = (inputs['symptom_chips'] as List<dynamic>? ?? [])
        .map((e) => e.toString())
        .where((e) => e.isNotEmpty)
        .toList();
    final redFlags = (inputs['reported_red_flags'] as List<dynamic>? ?? [])
        .map((e) => e.toString())
        .where((e) => e.isNotEmpty)
        .toList();
    final symptomText = inputs['symptom_text']?.toString().trim() ?? '';
    final bodyPart = inputs['body_part']?.toString() ?? '';
    final durationDays = (inputs['duration_days'] as num?)?.toDouble();
    final pregnant = inputs['pregnant_or_nursing'] == true;

    final skinType = inputs['skin_type']?.toString() ?? '';
    final ageGroup = inputs['age_group']?.toString() ?? '';
    final concern = inputs['concern']?.toString() ?? '';
    final sensitive = inputs['sensitive'] as bool?;

    final hasAnyField =
        symptomChips.isNotEmpty ||
        redFlags.isNotEmpty ||
        symptomText.isNotEmpty ||
        (bodyPart.isNotEmpty && bodyPart != 'unspecified') ||
        durationDays != null ||
        pregnant ||
        skinType.isNotEmpty ||
        ageGroup.isNotEmpty ||
        concern.isNotEmpty ||
        sensitive == true;

    if (!hasAnyField) return const SizedBox.shrink();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.playlist_add_check_rounded,
                  color: accentColor,
                  size: 20,
                ),
                const SizedBox(width: 8),
                const Text(
                  'What You Entered',
                  style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                ),
              ],
            ),
            const SizedBox(height: 10),
            if (symptomChips.isNotEmpty) ...[
              Text(
                'Symptoms',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: pharma.textMuted,
                ),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: symptomChips
                    .map((s) => Chip(label: Text(prettifySnakeLabel(s))))
                    .toList(),
              ),
              const SizedBox(height: 10),
            ],
            if (symptomText.isNotEmpty) ...[
              _InputInfoRow(label: 'Notes', value: symptomText),
            ],
            if (bodyPart.isNotEmpty && bodyPart != 'unspecified')
              _InputInfoRow(
                label: 'Affected Area',
                value: bodyPart.split(', ').map(prettifySnakeLabel).join(', '),
              ),
            if (durationDays != null)
              _InputInfoRow(
                label: 'Duration',
                value: _formatDuration(durationDays),
              ),
            if (skinType.isNotEmpty)
              _InputInfoRow(label: 'Skin Type', value: skinType),
            if (ageGroup.isNotEmpty)
              _InputInfoRow(label: 'Age Group', value: ageGroup),
            if (concern.isNotEmpty)
              _InputInfoRow(label: 'Skincare goals', value: concern),
            if (sensitive == true)
              const _InputInfoRow(
                label: 'Sensitivity',
                value: 'Sensitive skin',
              ),
            if (pregnant)
              const _InputInfoRow(
                label: 'Safety Filter',
                value: 'Pregnant or nursing enabled',
              ),
            if (redFlags.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                'Reported Red Flags',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: pharma.emergency,
                ),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: redFlags
                    .map(
                      (f) => Chip(
                        backgroundColor: pharma.emergency.withValues(
                          alpha: 0.14,
                        ),
                        label: Text(
                          prettifySnakeLabel(f),
                          style: TextStyle(color: pharma.emergency),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ],
          ],
        ),
      ),
    );
  }

  String _formatDuration(double days) {
    if (days < 3) return '< 3 days';
    if (days <= 7) return '3–7 days';
    if (days <= 14) return '1–2 weeks';
    return '2+ weeks';
  }
}

class _InputInfoRow extends StatelessWidget {
  const _InputInfoRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 112,
            child: Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: context.pharma.textMuted,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ImageQualitySummaryCard extends StatelessWidget {
  const _ImageQualitySummaryCard({required this.quality});

  final ImageQualityReport quality;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.photo_size_select_actual_rounded,
                  color: pharma.mode2Primary,
                  size: 20,
                ),
                const SizedBox(width: 8),
                const Text(
                  'Photo Quality Check',
                  style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _QualityChip(
                  label: 'Grade',
                  value: prettifySnakeLabel(quality.qualityGrade),
                  cs: cs,
                  pharma: pharma,
                ),
                _QualityChip(
                  label: 'Size',
                  value: '${quality.width}x${quality.height}',
                  cs: cs,
                  pharma: pharma,
                ),
                _QualityChip(
                  label: 'Sharpness',
                  value: quality.blurScore.toStringAsFixed(0),
                  cs: cs,
                  pharma: pharma,
                ),
                _QualityChip(
                  label: 'Brightness',
                  value: quality.meanBrightness.toStringAsFixed(0),
                  cs: cs,
                  pharma: pharma,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _QualityChip extends StatelessWidget {
  const _QualityChip({
    required this.label,
    required this.value,
    required this.cs,
    required this.pharma,
  });

  final String label;
  final String value;
  final ColorScheme cs;
  final PharmaColors pharma;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: cs.surfaceContainerLow,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: pharma.borderSubtle),
      ),
      child: Text(
        '$label: $value',
        style: TextStyle(
          fontSize: 12.5,
          fontWeight: FontWeight.w600,
          color: pharma.textMuted,
        ),
      ),
    );
  }
}

class _LegacySummaryFallbackCard extends StatelessWidget {
  const _LegacySummaryFallbackCard({required this.record});

  final SavedScanRecord record;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final urgColor = urgencyColorFor(context, record.urgency);
    return Column(
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      urgencyIconFor(record.urgency),
                      color: urgColor,
                      size: 22,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        prettifySnakeLabel(record.urgency),
                        style: TextStyle(
                          fontSize: 14.5,
                          fontWeight: FontWeight.w800,
                          color: urgColor,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  record.summary.isNotEmpty
                      ? record.summary
                      : 'Check recorded on this device.',
                  style: const TextStyle(fontSize: 14, height: 1.45),
                ),
                const SizedBox(height: 10),
                Text(
                  'Full care guidance is saved automatically for new scans.',
                  style: TextStyle(fontSize: 12.5, color: pharma.textMuted),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        const PharmaDisclaimerFooter(),
      ],
    );
  }
}
