import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';

class Mode2Screen extends StatefulWidget {
  const Mode2Screen({super.key});

  @override
  State<Mode2Screen> createState() => _Mode2ScreenState();
}

class _Mode2ScreenState extends State<Mode2Screen> {
  final _picker = ImagePicker();
  final _quickChips = <String>{};
  final _quickRedFlags = <String>{};

  Uint8List? _imageBytes;
  String _filename = 'skin_scan.jpg';
  bool _returnGradcam = true;
  bool _loading = false;
  String? _error;

  Mode2Response? _mode2Result;
  FusionResponse? _fusionResult;

  Future<void> _pickImage(ImageSource source) async {
    try {
      final picked = await _picker.pickImage(
        source: source,
        maxWidth: 1600,
        maxHeight: 1600,
        imageQuality: 92,
      );
      if (picked == null) return;
      final bytes = await picked.readAsBytes();
      if (!mounted) return;
      setState(() {
        _imageBytes = bytes;
        _filename = picked.name;
        _mode2Result = null;
        _fusionResult = null;
        _error = null;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Could not access photo: $e');
    }
  }

  Future<void> _runScan() async {
    final bytes = _imageBytes;
    if (bytes == null) {
      setState(() => _error = 'Take or choose a clear close-up photo first.');
      return;
    }

    setState(() {
      _loading = true;
      _error = null;
    });

    final state = context.read<AppState>();
    final pending = state.pendingFusion;
    final client = state.apiClient;

    try {
      final useFusion =
          (pending != null && pending.hasAnySymptom) || _quickChips.isNotEmpty;

      if (useFusion) {
        final chips = pending != null && pending.hasAnySymptom
            ? pending.symptomChips
            : _quickChips.toList();
        final text = pending?.symptomText ?? '';
        final bodyPart = pending?.bodyPart ?? 'unspecified';
        final duration = pending?.durationDays;
        final flags = pending != null && pending.hasAnySymptom
            ? pending.reportedRedFlags
            : _quickRedFlags.toList();
        final pregnant = pending?.pregnantOrNursing ?? false;

        final fusionResp = await client.analyzeFusion(
          imageBytes: bytes,
          filename: _filename,
          symptomText: text,
          symptomChips: chips,
          bodyPart: bodyPart,
          durationDays: duration,
          reportedRedFlags: flags,
          pregnantOrNursing: pregnant,
          returnGradcam: _returnGradcam,
        );
        if (!mounted) return;
        setState(() {
          _fusionResult = fusionResp;
          _mode2Result = fusionResp.mode2;
        });

        if (!fusionResp.mode2.isRetakeRequired) {
          await state.addHistoryRecord(
            SavedScanRecord(
              id: DateTime.now().millisecondsSinceEpoch.toString(),
              mode: 'fusion',
              title: fusionResp.mode2.triage.displayName,
              urgency: fusionResp.mode2.triage.urgency,
              summary: 'Fusion (Photo + ${chips.length} symptoms)',
              createdAtIso: DateTime.now().toIso8601String(),
              details: {
                'inputs': {
                  'symptom_chips': chips,
                  'symptom_text': text.trim(),
                  'body_part': bodyPart,
                  'duration_days': duration,
                  'reported_red_flags': flags,
                  'pregnant_or_nursing': pregnant,
                },
                if (fusionResp.rawJson != null)
                  'response': stripLargeImageFields(fusionResp.rawJson!),
              },
            ),
          );
        }
      } else {
        final m2Resp = await client.analyzeMode2(
          imageBytes: bytes,
          filename: _filename,
          returnGradcam: _returnGradcam,
          reportedRedFlags: _quickRedFlags.toList(),
        );
        if (!mounted) return;
        setState(() {
          _mode2Result = m2Resp;
          _fusionResult = null;
        });

        if (!m2Resp.isRetakeRequired) {
          await state.addHistoryRecord(
            SavedScanRecord(
              id: DateTime.now().millisecondsSinceEpoch.toString(),
              mode: 'mode2',
              title: m2Resp.triage.displayName,
              urgency: m2Resp.triage.urgency,
              summary: m2Resp.top1 != null
                  ? 'Top visual match ${(m2Resp.top1!.probability * 100).toStringAsFixed(0)}%'
                  : 'Photo scan completed',
              createdAtIso: DateTime.now().toIso8601String(),
              details: {
                'inputs': {
                  'reported_red_flags': _quickRedFlags.toList(),
                },
                if (m2Resp.rawJson != null)
                  'response': stripLargeImageFields(m2Resp.rawJson!),
              },
            ),
          );
        }
      }
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      client.dispose();
      if (mounted) setState(() => _loading = false);
    }
  }

  void _showSourceSheet() {
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ListTile(
                leading: const Icon(Icons.photo_camera_rounded),
                title: const Text('Take Photo with Camera'),
                onTap: () {
                  Navigator.pop(ctx);
                  _pickImage(ImageSource.camera);
                },
              ),
              ListTile(
                leading: const Icon(Icons.photo_library_rounded),
                title: const Text('Choose from Gallery'),
                onTap: () {
                  Navigator.pop(ctx);
                  _pickImage(ImageSource.gallery);
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final pending = state.pendingFusion;
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;
    final catalog = state.catalog;

    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          tooltip: 'Back',
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => context.read<AppState>().goBackTab(),
        ),
        title: Text(
          pending != null && pending.hasAnySymptom
              ? 'Combined Photo & Symptom Scan'
              : 'Medical Skin Scan',
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 6, 16, 32),
        children: [
          // Attached Symptoms Banner from Mode 1
          if (pending != null && pending.hasAnySymptom) ...[
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: pharma.mode1Primary.withValues(alpha: 0.14),
                borderRadius: BorderRadius.circular(18),
                border: Border.all(
                  color: pharma.mode1Primary.withValues(alpha: 0.45),
                ),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.merge_type_rounded, color: pharma.mode1Primary),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Your Symptoms Are Attached',
                          style: TextStyle(
                            color: pharma.mode1Primary,
                            fontSize: 13.5,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          pending.symptomChips.isNotEmpty
                              ? pending.symptomChips
                                  .map(prettifySnakeLabel)
                                  .join(', ')
                              : pending.symptomText,
                          style: const TextStyle(fontSize: 13),
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    tooltip: 'Detach symptoms',
                    onPressed: state.clearPendingFusion,
                    icon: const Icon(Icons.close_rounded, size: 18),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
          ],

          // Photo Framing Card & Preview
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (_imageBytes == null) ...[
                    Container(
                      padding: const EdgeInsets.all(18),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [
                            pharma.mode2Primary.withValues(alpha: 0.16),
                            pharma.mode2Secondary.withValues(alpha: 0.08),
                          ],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(
                          color: pharma.mode2Primary.withValues(alpha: 0.35),
                        ),
                      ),
                      child: Column(
                        children: [
                          Icon(
                            Icons.center_focus_strong_rounded,
                            size: 46,
                            color: pharma.mode2Primary,
                          ),
                          const SizedBox(height: 10),
                          const Text(
                            'Capture a Clear Close-Up',
                            style: TextStyle(
                              fontSize: 16.5,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            '• Bright indirect daylight\n• Avoid harsh flash glare\n• Hold steady so skin fills the frame',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 13,
                              height: 1.45,
                              color: pharma.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ] else ...[
                    ClipRRect(
                      borderRadius: BorderRadius.circular(16),
                      child: AspectRatio(
                        aspectRatio: 1.15,
                        child: Image.memory(
                          _imageBytes!,
                          fit: BoxFit.cover,
                        ),
                      ),
                    ),
                  ],
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: FilledButton.tonalIcon(
                          onPressed: _loading
                              ? null
                              : () => _pickImage(ImageSource.camera),
                          icon: const Icon(Icons.photo_camera_rounded),
                          label: const Text('Camera'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: _loading
                              ? null
                              : () => _pickImage(ImageSource.gallery),
                          icon: const Icon(Icons.photo_library_rounded),
                          label: const Text('Gallery'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  SwitchListTile.adaptive(
                    contentPadding: EdgeInsets.zero,
                    title: const Text(
                      'Generate AI Focus Heatmap (Grad-CAM)',
                      style: TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    value: _returnGradcam,
                    onChanged: (v) => setState(() => _returnGradcam = v),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Optional Quick Symptom + Red Flag Attachment (when not already from Mode 1)
          if (pending == null || !pending.hasAnySymptom) ...[
            Card(
              child: ExpansionTile(
                shape: const Border(),
                leading: Icon(Icons.add_circle_outline_rounded,
                    color: pharma.mode1Primary),
                title: Text(
                  _quickChips.isEmpty && _quickRedFlags.isEmpty
                      ? 'Add Symptoms or Red Flags (Optional)'
                      : 'Symptoms (${_quickChips.length}) • Red Flags (${_quickRedFlags.length})',
                  style: const TextStyle(
                    fontSize: 14.5,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                subtitle: Text(
                  'Combines symptoms with photo for higher accuracy',
                  style: TextStyle(fontSize: 12, color: pharma.textMuted),
                ),
                childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                children: [
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Text(
                      'Common Symptoms',
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w700,
                        color: pharma.textMuted,
                      ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: catalog.symptomChips.take(12).map((chip) {
                      final sel = _quickChips.contains(chip.id);
                      return FilterChip(
                        label: Text(chip.label),
                        selected: sel,
                        selectedColor:
                            pharma.mode1Primary.withValues(alpha: 0.22),
                        onSelected: (v) {
                          setState(() {
                            if (v) {
                              _quickChips.add(chip.id);
                            } else {
                              _quickChips.remove(chip.id);
                            }
                          });
                        },
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Text(
                      'Safety Red Flags',
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w700,
                        color: pharma.emergency,
                      ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: catalog.redFlagChips.take(8).map((flag) {
                      final sel = _quickRedFlags.contains(flag);
                      return FilterChip(
                        label: Text(prettifySnakeLabel(flag)),
                        selected: sel,
                        selectedColor: pharma.emergency.withValues(alpha: 0.22),
                        onSelected: (v) {
                          setState(() {
                            if (v) {
                              _quickRedFlags.add(flag);
                            } else {
                              _quickRedFlags.remove(flag);
                            }
                          });
                        },
                      );
                    }).toList(),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
          ],

          if (_error != null) ...[
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: pharma.emergency.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: pharma.emergency.withValues(alpha: 0.4)),
              ),
              child: Text(
                _error!,
                style: TextStyle(color: pharma.emergency, fontSize: 13.5),
              ),
            ),
            const SizedBox(height: 12),
          ],

          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: _loading ? null : _runScan,
              style: FilledButton.styleFrom(
                backgroundColor: pharma.mode2Primary,
                foregroundColor: Colors.white,
              ),
              icon: _loading
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: Colors.white,
                      ),
                    )
                  : const Icon(Icons.biotech_rounded),
              label: Text(
                _loading
                    ? 'Running AI Screening...'
                    : ((pending != null && pending.hasAnySymptom) ||
                            _quickChips.isNotEmpty)
                        ? 'Analyze Photo + Symptoms'
                        : 'Analyze Skin Photo',
              ),
            ),
          ),

          if (_mode2Result != null) ...[
            const SizedBox(height: 22),
            if (_mode2Result!.isRetakeRequired)
              QualityRetakeCard(
                quality: _mode2Result!.quality,
                onRetake: _showSourceSheet,
              )
            else ...[
              UrgencyBannerCard(
                triage: _mode2Result!.triage,
                status: _mode2Result!.status,
              ),
              const SizedBox(height: 12),
              if (_fusionResult?.fusion != null) ...[
                FusionComparisonCard(fusion: _fusionResult!.fusion!),
                const SizedBox(height: 12),
              ],
              DifferentialProbCard(
                title: 'Visual AI Top-3 Differential',
                items: _mode2Result!.top3Differential,
                accentColor: pharma.mode2Primary,
              ),
              if (_imageBytes != null && _mode2Result!.gradcamBytes != null) ...[
                const SizedBox(height: 12),
                GradCamViewerCard(
                  originalBytes: _imageBytes!,
                  gradcamBytes: _mode2Result!.gradcamBytes!,
                  accentColor: pharma.mode2Primary,
                  caption:
                      'Focus: ${prettifySnakeLabel(_mode2Result!.top1?.label ?? '')}',
                ),
              ],
              const SizedBox(height: 12),
              TriageGuidanceCards(triage: _mode2Result!.triage),
            ],
          ],
          if (cs.brightness == Brightness.dark) const SizedBox.shrink(),
        ],
      ),
    );
  }
}
