import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';

class Mode3Screen extends StatefulWidget {
  const Mode3Screen({super.key});

  @override
  State<Mode3Screen> createState() => _Mode3ScreenState();
}

class _Mode3ScreenState extends State<Mode3Screen> {
  final _picker = ImagePicker();

  Uint8List? _imageBytes;
  String _filename = 'face_selfie.jpg';

  String? _ageGroup;
  String? _skinType;
  String? _concern;
  bool? _sensitive;
  bool _pregnantOrNursing = false;
  bool _returnGradcam = true;

  bool _loading = false;
  String? _error;
  Mode3Response? _result;

  Future<void> _pickSelfie(ImageSource source) async {
    try {
      final picked = await _picker.pickImage(
        source: source,
        preferredCameraDevice: CameraDevice.front,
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
        _result = null;
        _error = null;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Could not access photo: $e');
    }
  }

  Future<void> _runAnalysis({String? focusTrait}) async {
    final bytes = _imageBytes;
    if (bytes == null) {
      setState(() => _error = 'Take or choose a clear front-facing photo first.');
      return;
    }

    setState(() {
      _loading = true;
      _error = null;
    });

    final state = context.read<AppState>();
    final client = state.apiClient;
    try {
      final resp = await client.analyzeMode3(
        imageBytes: bytes,
        filename: _filename,
        ageGroup: _ageGroup,
        skinType: _skinType,
        sensitive: _sensitive,
        concern: _concern,
        pregnantOrNursing: _pregnantOrNursing,
        returnGradcam: _returnGradcam,
        gradcamTrait: focusTrait,
      );
      if (!mounted) return;
      setState(() => _result = resp);

      if (!resp.isRetakeRequired && focusTrait == null) {
        final targeted = resp.routine?.targetedTraits ?? [];
        await state.addHistoryRecord(
          SavedScanRecord(
            id: DateTime.now().millisecondsSinceEpoch.toString(),
            mode: 'mode3',
            title: 'Skincare Face Analysis',
            urgency: 'self_care',
            summary: targeted.isNotEmpty
                ? 'Routine for ${targeted.join(", ")}'
                : 'Balanced skin maintenance',
            createdAtIso: DateTime.now().toIso8601String(),
            details: {
              'inputs': {
                if (_skinType != null) 'skin_type': _skinType,
                if (_ageGroup != null) 'age_group': _ageGroup,
                if (_concern != null) 'concern': _concern,
                if (_sensitive != null) 'sensitive': _sensitive,
                'pregnant_or_nursing': _pregnantOrNursing,
              },
              if (resp.rawJson != null)
                'response': stripLargeImageFields(resp.rawJson!),
            },
          ),
        );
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
                leading: const Icon(Icons.face_rounded),
                title: const Text('Take Front Selfie'),
                onTap: () {
                  Navigator.pop(ctx);
                  _pickSelfie(ImageSource.camera);
                },
              ),
              ListTile(
                leading: const Icon(Icons.photo_library_rounded),
                title: const Text('Choose Selfie from Gallery'),
                onTap: () {
                  Navigator.pop(ctx);
                  _pickSelfie(ImageSource.gallery);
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
    final quizOpts = state.catalog.mode3QuizOptions;
    final pharma = context.pharma;
    final displayedResult = _result ?? state.savedRoutine;
    final showingSavedOnly = _result == null && state.savedRoutine != null;

    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          tooltip: 'Back',
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => context.read<AppState>().goBackTab(),
        ),
        title: const Text('Skincare Studio'),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 6, 16, 32),
        children: [
          // Gradient Banner
          Container(
            padding: const EdgeInsets.all(15),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                colors: [pharma.mode3Primary, pharma.mode3Secondary],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(18),
            ),
            child: const Row(
              children: [
                Icon(Icons.auto_awesome_rounded, color: Colors.white, size: 28),
                SizedBox(width: 12),
                Expanded(
                  child: Text(
                    'Detect facial traits & build a conflict-free AM/PM routine tailored to your skin.',
                    style: TextStyle(
                      color: Colors.white,
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      height: 1.35,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

          // Selfie Picker Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (_imageBytes == null)
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: pharma.mode3Primary.withValues(alpha: 0.10),
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(
                          color: pharma.mode3Primary.withValues(alpha: 0.35),
                        ),
                      ),
                      child: Row(
                        children: [
                          Icon(Icons.face_retouching_natural_rounded,
                              size: 38, color: pharma.mode3Primary),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              'Clean face, natural daylight, no heavy filters for accurate facial trait detection.',
                              style: TextStyle(
                                fontSize: 13,
                                height: 1.35,
                                color: pharma.textMuted,
                              ),
                            ),
                          ),
                        ],
                      ),
                    )
                  else
                    ClipRRect(
                      borderRadius: BorderRadius.circular(16),
                      child: AspectRatio(
                        aspectRatio: 1.15,
                        child: Image.memory(_imageBytes!, fit: BoxFit.cover),
                      ),
                    ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: FilledButton.tonalIcon(
                          onPressed: _loading
                              ? null
                              : () => _pickSelfie(ImageSource.camera),
                          icon: const Icon(Icons.photo_camera_front_rounded),
                          label: const Text('Selfie'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: _loading
                              ? null
                              : () => _pickSelfie(ImageSource.gallery),
                          icon: const Icon(Icons.photo_library_rounded),
                          label: const Text('Gallery'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Optional 10-Second Profile Quiz
          Card(
            child: ExpansionTile(
              shape: const Border(),
              initiallyExpanded: _result == null && state.savedRoutine == null,
              leading: Icon(Icons.tune_rounded, color: pharma.mode3Primary),
              title: const Text(
                '10-Second Profile (Optional)',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Leave blank to auto-infer from your selfie',
                style: TextStyle(fontSize: 12, color: pharma.textMuted),
              ),
              childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
              children: [
                _QuizLabel('Skin Type'),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: quizOpts.skinTypes.map((st) {
                    final sel = _skinType == st;
                    return ChoiceChip(
                      label: Text(st),
                      selected: sel,
                      selectedColor:
                          pharma.mode3Primary.withValues(alpha: 0.22),
                      onSelected: (v) =>
                          setState(() => _skinType = v ? st : null),
                    );
                  }).toList(),
                ),
                const SizedBox(height: 12),
                _QuizLabel('Age Group'),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: quizOpts.ageGroups.map((ag) {
                    final sel = _ageGroup == ag;
                    return ChoiceChip(
                      label: Text(ag),
                      selected: sel,
                      selectedColor:
                          pharma.mode3Primary.withValues(alpha: 0.22),
                      onSelected: (v) =>
                          setState(() => _ageGroup = v ? ag : null),
                    );
                  }).toList(),
                ),
                const SizedBox(height: 12),
                _QuizLabel('Top Skincare Goal'),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: quizOpts.concerns.map((c) {
                    final sel = _concern == c;
                    return ChoiceChip(
                      label: Text(c),
                      selected: sel,
                      selectedColor:
                          pharma.mode3Secondary.withValues(alpha: 0.22),
                      onSelected: (v) =>
                          setState(() => _concern = v ? c : null),
                    );
                  }).toList(),
                ),
                const SizedBox(height: 12),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Skin stings / gets red easily',
                      style:
                          TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  value: _sensitive ?? false,
                  onChanged: (v) => setState(() => _sensitive = v),
                ),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Pregnant or nursing (Retinoid/BHA filter)',
                      style:
                          TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  value: _pregnantOrNursing,
                  onChanged: (v) => setState(() => _pregnantOrNursing = v),
                ),
                SwitchListTile.adaptive(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Show AI Focus Heatmap (Grad-CAM)',
                      style:
                          TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  value: _returnGradcam,
                  onChanged: (v) => setState(() => _returnGradcam = v),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),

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
              onPressed: _loading ? null : () => _runAnalysis(),
              style: FilledButton.styleFrom(
                backgroundColor: pharma.mode3Primary,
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
                  : const Icon(Icons.spa_rounded),
              label: Text(
                _loading
                    ? 'Building Your Routine...'
                    : 'Analyze Skin & Build Routine',
              ),
            ),
          ),

          if (displayedResult != null) ...[
            const SizedBox(height: 22),
            if (showingSavedOnly)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Row(
                  children: [
                    Icon(Icons.bookmark_rounded,
                        size: 18, color: pharma.mode3Primary),
                    const SizedBox(width: 6),
                    Text(
                      'Viewing Your Saved Routine',
                      style: TextStyle(
                        fontSize: 13.5,
                        fontWeight: FontWeight.w800,
                        color: pharma.mode3Primary,
                      ),
                    ),
                  ],
                ),
              ),
            if (displayedResult.isRetakeRequired)
              QualityRetakeCard(
                quality: displayedResult.quality,
                onRetake: _showSourceSheet,
              )
            else ...[
              // Detected Traits
              SkincareTraitsCard(
                traits: displayedResult.traits,
                activeGradcamTrait: displayedResult.gradcamTrait,
                onTapTrait: _imageBytes != null
                    ? (trait) => _runAnalysis(focusTrait: trait)
                    : null,
              ),
              if (_imageBytes != null &&
                  displayedResult.gradcamBytes != null) ...[
                const SizedBox(height: 12),
                GradCamViewerCard(
                  originalBytes: _imageBytes!,
                  gradcamBytes: displayedResult.gradcamBytes!,
                  accentColor: pharma.mode3Primary,
                  caption:
                      'Trait Focus: ${prettifySnakeLabel(displayedResult.gradcamTrait ?? '')}',
                ),
              ],
              if (displayedResult.routine != null) ...[
                const SizedBox(height: 12),
                SkincareRoutineCardsView(
                  routine: displayedResult.routine!,
                  isSaved: state.savedRoutine == displayedResult,
                  onSave: _result != null
                      ? () async {
                          await state.saveRoutine(_result!);
                          if (!context.mounted) return;
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('AM/PM Routine saved locally!'),
                            ),
                          );
                        }
                      : null,
                  onRemoveSaved: state.savedRoutine != null
                      ? () async {
                          await state.clearSavedRoutine();
                          if (!context.mounted) return;
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Saved routine removed.'),
                            ),
                          );
                        }
                      : null,
                ),
              ],
            ],
          ],
        ],
      ),
    );
  }
}

class _QuizLabel extends StatelessWidget {
  const _QuizLabel(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Text(
          text,
          style: TextStyle(
            fontSize: 12.5,
            fontWeight: FontWeight.w700,
            color: context.pharma.textMuted,
          ),
        ),
      ),
    );
  }
}
