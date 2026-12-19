import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../models/triage_models.dart';

// Only allowlisted summary fields can leave encrypted history.
String reportText(SavedScanRecord r) {
  final response = r.details?['response'];
  final inputs = r.details?['inputs'];
  final lines = [
    'Personal screening summary • Not a diagnosis',
    'Recorded ${r.createdAtIso}',
    r.title,
    'Recorded urgency: ${r.urgency.replaceAll("_", " ")}',
    r.summary,
  ];
  void field(String label, dynamic value) {
    if (value is List) value = value.whereType<String>().join('; ');
    if (value is! String && value is! num) return;
    if (value.toString().trim().isNotEmpty) {
      lines.add('$label: ${value.toString().replaceAll("_", " ")}');
    }
  }

  if (inputs is Map) {
    field('Area', inputs['body_part']);
    field('Duration in days', inputs['duration_days']);
    field('Concerns', inputs['concern']);
    field('Selected symptoms', inputs['symptom_chips']);
    field('Reported red flags', inputs['reported_red_flags']);
  }
  void assessment(Map data) {
    field('Model', data['model_version']);
    field('Status', data['status']);
    final triage = data['triage'];
    if (triage is Map) {
      field('Guidance', triage['display_name']);
      field('Urgency', triage['urgency']);
      field('Cautions', triage['cautions']);
      field('Watch for', triage['red_flags']);
    }
    if (data['traits'] is List) {
      lines.add('Model scores (not severity)');
      for (final t in (data['traits'] as List).whereType<Map>()) {
        if (t['probability'] is num && t['display_name'] is String) {
          field(t['display_name'], '${(100 * t['probability']).round()}%');
        }
      }
    }
  }

  if (response is Map) {
    if (r.mode == 'fusion') {
      for (final mode in ['mode1', 'mode2']) {
        if (response[mode] is Map) {
          lines.add(mode == 'mode1' ? 'Symptoms' : 'Photo scan');
          assessment(response[mode]);
        }
      }
    } else {
      assessment(response);
    }
  }
  lines.add(
    'Review the original assessment and any symptoms with a clinician.',
  );
  return lines.join('\n\n');
}

Future<void> exportReport(BuildContext context, SavedScanRecord record) async {
  final yes = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: const Text('Save personal PDF?'),
      content: const Text(
        'The summary can include symptoms and screening results. The copy is outside encrypted app storage. Choose a private location. No photos are included.',
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(ctx),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(ctx, true),
          child: const Text('Choose location'),
        ),
      ],
    ),
  );
  if (yes != true || !context.mounted) return;
  bool? ok;
  try {
    ok = await const MethodChannel('pharmasafe/report')
        .invokeMethod<bool>('pdf', reportText(record));
  } catch (_) {
    ok = false;
  }
  if (context.mounted && ok != null) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          ok ? 'PDF saved' : 'Could not save PDF. Try Android device storage.',
        ),
      ),
    );
  }
}
