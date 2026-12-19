import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../models/triage_models.dart';
import '../models/symptom_questions.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';

class Mode1Screen extends StatefulWidget {
  const Mode1Screen({super.key});

  @override
  State<Mode1Screen> createState() => _Mode1ScreenState();
}

class _Mode1ScreenState extends State<Mode1Screen> {
  final _textCtrl = TextEditingController();
  final _selectedChips = <String>{};
  final _selectedRedFlags = <String>{};
  final _bodyParts = <String>{};
  String get _bodyPart =>
      _bodyParts.isEmpty ? 'unspecified' : _bodyParts.join(', ');
  double? _durationDays;
  int _revision = 0;
  bool _pregnantOrNursing = false;
  bool _loading = false;
  String? _error;
  Mode1Response? _result;

  static const _skinChips = {
    'itchy',
    'intense_night_itch',
    'redness',
    'raised_patch',
    'discolored_patch',
    'ring_border',
    'scaly_flaky',
    'thick_scaly_plaque',
    'dry_cracked',
    'blisters_fluid',
    'painful_tingling',
    'one_sided_rash',
    'pus_bumps',
    'crusting_oozing',
    'spreading_redness',
    'hives_welts',
    'white_patches',
    'clogged_pores',
  };

  static const _woundChips = {
    'painful_burn',
    'raw_broken_skin',
    'open_wound',
    'bleeding',
    'swelling',
  };

  static const _generalChips = {
    'fever',
    'cough_cold_eyes',
    'sore_throat',
    'mouth_sores',
    'swollen_lymph_nodes',
    'stomach_nausea',
    'headache_pain',
    'joint_muscle_pain',
  };

  @override
  void dispose() {
    _textCtrl.dispose();
    super.dispose();
  }

  void _edit(VoidCallback change) {
    setState(() {
      change();
      _revision++;
      _result = null;
      _error = null;
    });
  }

  Future<void> _review(
    List<SymptomQuestion> questions,
    Map<String, SymptomChip> catalog,
  ) async {
    FocusScope.of(context).unfocus();
    final draft = {..._selectedChips};
    final answers = await showGlassSheet<Set<String>>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheet) => StatefulBuilder(
        builder: (context, update) {
          // Keep initial questions available while answers reveal new topics.
          final prompts = {
            for (final q in [
              ...questions,
              ...symptomQuestions(_textCtrl.text, draft),
            ])
              if (q.options.any(catalog.containsKey)) q.title: q,
          };
          // Answers must remain editable if their parent prompt disappears.
          final remaining = draft.difference(_selectedChips)
            ..removeAll(prompts.values.expand((q) => q.options));
          if (remaining.isNotEmpty) {
            const title = 'Other details you selected';
            prompts[title] = (title: title, options: remaining.toList());
          }
          return SafeArea(
            top: false,
            child: ConstrainedBox(
              constraints: BoxConstraints(
                maxHeight: MediaQuery.sizeOf(context).height * .8,
              ),
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Flexible(
                      child: SingleChildScrollView(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'A few more details',
                              style: Theme.of(context).textTheme.titleLarge,
                            ),
                            const SizedBox(height: 6),
                            const Text(
                              'Select only what you’ve noticed. Leave anything you’re unsure about blank.',
                            ),
                            for (final question in prompts.values) ...[
                              const SizedBox(height: 16),
                              Text(
                                question.title,
                                style: Theme.of(context).textTheme.titleSmall,
                              ),
                              const SizedBox(height: 6),
                              Wrap(
                                spacing: 8,
                                runSpacing: 4,
                                children: [
                                  for (final id in question.options)
                                    if (catalog.containsKey(id))
                                      FilterChip(
                                        key: ValueKey('detail-$id'),
                                        label: Text(catalog[id]!.label),
                                        selected: draft.contains(id),
                                        onSelected:
                                            draft.length >= 30 &&
                                                !draft.contains(id)
                                            ? null
                                            : (value) {
                                                update(
                                                  () => value
                                                      ? draft.add(id)
                                                      : draft.remove(id),
                                                );
                                              },
                                      ),
                                ],
                              ),
                            ],
                          ],
                        ),
                      ),
                    ),
                    if (draft.length >= 30)
                      const Text('You can select up to 30 symptoms.'),
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: () => Navigator.pop(sheet, draft),
                      child: const Text('Apply details'),
                    ),
                    TextButton(
                      onPressed: () => Navigator.pop(sheet),
                      child: const Text('Cancel'),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
    if (!mounted || answers == null) return;
    _edit(
      () => _selectedChips
        ..clear()
        ..addAll(answers),
    );
  }

  Future<void> _analyze() async {
    if (_selectedChips.isEmpty && _textCtrl.text.trim().isEmpty) {
      setState(() {
        _error = 'Select at least one symptom chip or type what you feel.';
      });
      return;
    }

    final revision = _revision;
    setState(() {
      _loading = true;
      _error = null;
    });

    final state = context.read<AppState>();
    final client = state.apiClient;
    try {
      final resp = await client.analyzeMode1(
        symptomText: _textCtrl.text,
        symptomChips: _selectedChips.toList(),
        bodyPart: _bodyPart,
        durationDays: _durationDays,
        reportedRedFlags: _selectedRedFlags.toList(),
        pregnantOrNursing: _pregnantOrNursing,
      );
      if (!mounted || revision != _revision) return;
      setState(() => _result = resp);

      await state.addHistoryRecord(
        SavedScanRecord(
          id: DateTime.now().millisecondsSinceEpoch.toString(),
          mode: 'mode1',
          title:
              resp.triage?.displayName ??
              prettifySnakeLabel(resp.top1?.label ?? 'Symptom Check'),
          urgency: resp.triage?.urgency ?? 'pharmacist_or_gp',
          summary: _selectedChips.isNotEmpty
              ? _selectedChips.map(prettifySnakeLabel).take(4).join(', ')
              : _textCtrl.text.trim(),
          createdAtIso: DateTime.now().toIso8601String(),
          details: {
            'inputs': {
              'symptom_chips': _selectedChips.toList(),
              'symptom_text': _textCtrl.text.trim(),
              'body_part': _bodyPart,
              'duration_days': _durationDays,
              'reported_red_flags': _selectedRedFlags.toList(),
              'pregnant_or_nursing': _pregnantOrNursing,
            },
            if (resp.rawJson != null) 'response': resp.rawJson,
          },
        ),
      );
    } catch (e) {
      if (!mounted || revision != _revision) return;
      setState(() => _error = e.toString());
    } finally {
      client.dispose();
      if (mounted) setState(() => _loading = false);
    }
  }

  void _sendToFusion() {
    context.read<AppState>().handoffSymptomsToMode2Fusion(
      PendingFusionContext(
        symptomText: _textCtrl.text,
        symptomChips: _selectedChips.toList(),
        bodyPart: _bodyPart,
        durationDays: _durationDays,
        reportedRedFlags: _selectedRedFlags.toList(),
        pregnantOrNursing: _pregnantOrNursing,
      ),
    );
  }

  int _scan = 0;

  void _reset() {
    FocusScope.of(context).unfocus();
    context.read<AppState>().clearPendingFusion();
    setState(() {
      _scan++;
      _durationDays = null;
      _bodyParts.clear();
      _selectedChips.clear();
      _selectedRedFlags.clear();
      _textCtrl.clear();
      _result = null;
      _error = null;
      _pregnantOrNursing = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final catalog = state.catalog;
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;

    final chipMap = {for (final c in catalog.symptomChips) c.id: c};
    final questions = _selectedRedFlags.isEmpty
        ? symptomQuestions(
            _textCtrl.text,
            _selectedChips,
          ).where((q) => q.options.any(chipMap.containsKey)).toList()
        : <SymptomQuestion>[];
    List<SymptomChip> filterGroup(Set<String> ids) =>
        ids.where(chipMap.containsKey).map((id) => chipMap[id]!).toList();

    final skincareChips = catalog.symptomChips
        .where(
          (c) =>
              !_skinChips.contains(c.id) &&
              !_woundChips.contains(c.id) &&
              !_generalChips.contains(c.id),
        )
        .toList();

    return SectionScaffold(
      accent: pharma.mode1Primary,
      appBar: AppBar(
        flexibleSpace: const GlassHeader(),
        leading: IconButton(
          tooltip: 'Back',
          icon: const Icon(Icons.arrow_back_rounded),
          onPressed: () => context.read<AppState>().goBackTab(),
        ),
        title: const Text('Symptom Check'),
        actions: [
          TextButton.icon(
            onPressed: _loading ? null : _reset,
            icon: const Icon(Icons.refresh_rounded, size: 18),
            label: const Text('New scan'),
          ),
        ],
      ),
      body: ListView(
        key: ValueKey(_scan),
        padding: sectionInsets(context, 12),
        children: [
          const Text(
            'What are you experiencing?',
            style: TextStyle(
              fontSize: 23,
              fontWeight: FontWeight.w700,
              letterSpacing: -.6,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'Choose all that apply or describe your symptoms below.',
            style: TextStyle(
              color: pharma.textMuted,
              fontSize: 14,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 20),
          // Symptom Groups
          _ChipSectionCard(
            title: 'Skin & Rash Symptoms',
            icon: Icons.grain_rounded,
            accent: pharma.mode1Primary,
            chips: filterGroup(_skinChips),
            selected: _selectedChips,
            onToggle: _toggleChip,
          ),
          const SizedBox(height: 12),
          _ChipSectionCard(
            title: 'Wounds & Burns',
            icon: Icons.healing_rounded,
            accent: pharma.urgentCare,
            chips: filterGroup(_woundChips),
            selected: _selectedChips,
            onToggle: _toggleChip,
          ),
          const SizedBox(height: 12),
          _ChipSectionCard(
            title: 'General / Systemic & Skincare',
            icon: Icons.thermostat_rounded,
            accent: pharma.mode3Primary,
            chips: [...filterGroup(_generalChips), ...skincareChips],
            selected: _selectedChips,
            onToggle: _toggleChip,
          ),
          const SizedBox(height: 14),

          // Body Part & Duration
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Affected Areas & Duration',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: catalog.bodyParts.map((part) {
                      final selected = _bodyParts.contains(part);
                      return FilterChip(
                        label: Text(prettifySnakeLabel(part)),
                        selected: selected,
                        selectedColor: pharma.mode1Primary.withValues(
                          alpha: 0.22,
                        ),
                        onSelected: (v) => _edit(
                          () => v
                              ? _bodyParts.add(part)
                              : _bodyParts.remove(part),
                        ),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  Text(
                    'How long has it been present?',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: pharma.textMuted,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children:
                        [
                          ('< 3 days', 2.0),
                          ('3–7 days', 5.0),
                          ('1–2 weeks', 10.0),
                          ('2+ weeks', 21.0),
                        ].map((opt) {
                          final selected = _durationDays == opt.$2;
                          return ChoiceChip(
                            label: Text(opt.$1),
                            selected: selected,
                            selectedColor: pharma.mode1Primary.withValues(
                              alpha: 0.22,
                            ),
                            onSelected: (value) => _edit(
                              () => _durationDays = value ? opt.$2 : null,
                            ),
                          );
                        }).toList(),
                  ),
                  const SizedBox(height: 12),
                  SwitchListTile.adaptive(
                    contentPadding: EdgeInsets.zero,
                    title: const Text(
                      'Pregnant or nursing',
                      style: TextStyle(
                        fontSize: 14.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    subtitle: Text(
                      'Adds pregnancy medication safety check',
                      style: TextStyle(fontSize: 12.5, color: pharma.textMuted),
                    ),
                    value: _pregnantOrNursing,
                    onChanged: (v) => _edit(() => _pregnantOrNursing = v),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Red Flags Accordion
          Card(
            child: ExpansionTile(
              shape: const Border(),
              leading: Icon(Icons.emergency_outlined, color: pharma.emergency),
              title: Text(
                _selectedRedFlags.isEmpty
                    ? 'Urgent Red-Flag Safety Check (Optional)'
                    : 'Red Flags Checked (${_selectedRedFlags.length})',
                style: TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  color: _selectedRedFlags.isEmpty
                      ? cs.onSurface
                      : pharma.emergency,
                ),
              ),
              subtitle: Text(
                'Check any serious symptoms like breathing trouble or high fever',
                style: TextStyle(fontSize: 12, color: pharma.textMuted),
              ),
              childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: catalog.redFlagChips.map((flag) {
                    final selected = _selectedRedFlags.contains(flag);
                    return FilterChip(
                      label: Text(prettifySnakeLabel(flag)),
                      selected: selected,
                      selectedColor: pharma.emergency.withValues(alpha: 0.22),
                      checkmarkColor: pharma.emergency,
                      onSelected: (v) {
                        _edit(() {
                          if (v) {
                            _selectedRedFlags.add(flag);
                          } else {
                            _selectedRedFlags.remove(flag);
                          }
                        });
                      },
                    );
                  }).toList(),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Optional Text Box
          TextField(
            controller: _textCtrl,
            onChanged: (_) => _edit(() {}),
            maxLines: 2,
            decoration: const InputDecoration(
              labelText: 'Anything else to mention? (Optional)',
              hintText: 'e.g. started after new soap, itchy at night...',
              prefixIcon: Icon(Icons.notes_rounded),
            ),
          ),
          const SizedBox(height: 16),

          if (questions.isNotEmpty) ...[
            OutlinedButton.icon(
              onPressed: _loading ? null : () => _review(questions, chipMap),
              icon: const Icon(Icons.checklist_rounded),
              label: const Text('Review related symptoms (optional)'),
            ),
            const SizedBox(height: 12),
          ],

          if (_error != null) ...[
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: pharma.emergency.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: pharma.emergency.withValues(alpha: 0.4),
                ),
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
              onPressed: _loading ? null : _analyze,
              icon: _loading
                  ? SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: cs.brightness == Brightness.dark
                            ? Colors.black
                            : Colors.white,
                      ),
                    )
                  : const Icon(Icons.psychology_rounded),
              label: Text(
                _loading ? 'Analyzing Symptoms...' : 'Analyze My Symptoms',
              ),
            ),
          ),

          if (_result != null) ...[
            const SizedBox(height: 24),
            if (_result!.triage != null)
              UrgencyBannerCard(
                triage: _result!.triage!,
                status: _result!.status,
              ),
            const SizedBox(height: 12),

            // Seamless Next Mode Routing Card
            if (_result!.recommendedNextMode == 'mode2_photo_scan') ...[
              _NextStepActionCard(
                title: 'Include a skin photo',
                subtitle:
                    'Compare a close-up photo with the symptoms you selected.',
                buttonLabel: 'Add photo',
                icon: Icons.add_a_photo_rounded,
                accent: pharma.mode2Primary,
                onPressed: _sendToFusion,
              ),
              const SizedBox(height: 12),
            ] else if (_result!.recommendedNextMode ==
                'mode3_skincare_scan') ...[
              _NextStepActionCard(
                title: 'Build Your AM/PM Skincare Routine',
                subtitle: 'Open Skincare Studio to detect facial traits and generate a safe AM/PM routine.',
                buttonLabel: 'Open Skincare Studio',
                icon: Icons.auto_awesome_rounded,
                accent: pharma.mode3Primary,
                onPressed: () => state.setTab(3),
              ),
              const SizedBox(height: 12),
            ],

            DifferentialProbCard(
              title: 'Top-3 Symptom Differential',
              items: _result!.top3Differential,
              accentColor: pharma.mode1Primary,
            ),
            const SizedBox(height: 12),
            if (_result!.triage != null)
              TriageGuidanceCards(triage: _result!.triage!),
          ],
        ],
      ),
    );
  }

  void _toggleChip(String id) {
    if (_selectedChips.length >= 30 && !_selectedChips.contains(id)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('You can select up to 30 symptoms.')),
      );
      return;
    }
    _edit(() {
      if (_selectedChips.contains(id)) {
        _selectedChips.remove(id);
      } else {
        _selectedChips.add(id);
      }
    });
  }
}

class _ChipSectionCard extends StatelessWidget {
  const _ChipSectionCard({
    required this.title,
    required this.icon,
    required this.accent,
    required this.chips,
    required this.selected,
    required this.onToggle,
  });

  final String title;
  final IconData icon;
  final Color accent;
  final List<SymptomChip> chips;
  final Set<String> selected;
  final ValueChanged<String> onToggle;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(15),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 19, color: accent),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: chips.map((chip) {
                final isSel = selected.contains(chip.id);
                return FilterChip(
                  label: Text(chip.label),
                  selected: isSel,
                  selectedColor: accent.withValues(alpha: 0.22),
                  checkmarkColor: accent,
                  onSelected: (_) => onToggle(chip.id),
                );
              }).toList(),
            ),
          ],
        ),
      ),
    );
  }
}

class _NextStepActionCard extends StatelessWidget {
  const _NextStepActionCard({
    required this.title,
    required this.subtitle,
    required this.buttonLabel,
    required this.icon,
    required this.accent,
    required this.onPressed,
  });

  final String title;
  final String subtitle;
  final String buttonLabel;
  final IconData icon;
  final Color accent;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        border: Border.all(color: Theme.of(context).dividerColor),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: TextStyle(
              color: accent,
              fontSize: 16.5,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            subtitle,
            style: TextStyle(
              color: Theme.of(context).colorScheme.onSurfaceVariant,
              fontSize: 13,
              height: 1.35,
            ),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: onPressed,
              style: FilledButton.styleFrom(
                backgroundColor: accent,
                foregroundColor: Theme.of(context).colorScheme.onPrimary,
              ),
              icon: Icon(icon),
              label: Text(buttonLabel),
            ),
          ),
        ],
      ),
    );
  }
}
