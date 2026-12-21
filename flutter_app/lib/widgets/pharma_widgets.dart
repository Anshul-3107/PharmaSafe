import 'dart:typed_data';

import 'package:flutter/services.dart' show HapticFeedback;

import 'package:material_ui/material_ui.dart';

import '../models/triage_models.dart';
import '../theme/app_theme.dart';
import 'glass.dart';

export 'glass.dart';
export 'assessment.dart';

class ThemeSwitchPill extends StatelessWidget {
  const ThemeSwitchPill({
    super.key,
    required this.currentMode,
    required this.onChanged,
  });

  final ThemeMode currentMode;
  final ValueChanged<ThemeMode> onChanged;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;
    final items = [
      (ThemeMode.system, Icons.brightness_auto_rounded, 'Auto'),
      (ThemeMode.light, Icons.light_mode_rounded, 'Light'),
      (ThemeMode.dark, Icons.dark_mode_rounded, 'Dark'),
    ];

    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: cs.surfaceContainer,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: pharma.borderSubtle),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: items.map((item) {
          final selected = currentMode == item.$1;
          return Semantics(
            button: true,
            selected: selected,
            label: '${item.$3} theme',
            child: InkWell(
              borderRadius: BorderRadius.circular(10),
              onTap: () => onChanged(item.$1),
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 180),
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 7,
                ),
                decoration: BoxDecoration(
                  color: selected ? cs.primary : Colors.transparent,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      item.$2,
                      size: 16,
                      color: selected ? cs.onPrimary : pharma.textMuted,
                    ),
                    const SizedBox(width: 4),
                    Text(
                      item.$3,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: selected ? cs.onPrimary : pharma.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}

/// Keeps the section accent on navigation and controls, separate from urgency.
class SectionScaffold extends StatelessWidget {
  const SectionScaffold({
    super.key,
    required this.accent,
    required this.appBar,
    required this.body,
  });
  final Color accent;
  final AppBar appBar;
  final Widget body;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    final scheme = theme.colorScheme.copyWith(
      primary: accent,
      onPrimary: dark ? const Color(0xFF141414) : Colors.white,
      primaryContainer: Color.alphaBlend(
        accent.withValues(alpha: .18),
        theme.colorScheme.surface,
      ),
      onPrimaryContainer: accent,
    );
    return Theme(
      data: theme.copyWith(
        colorScheme: scheme,
        appBarTheme: theme.appBarTheme.copyWith(
          backgroundColor: theme.scaffoldBackgroundColor,
          foregroundColor: accent,
          titleTextStyle: theme.appBarTheme.titleTextStyle?.copyWith(
            color: accent,
          ),
        ),
        chipTheme: theme.chipTheme.copyWith(
          backgroundColor: Color.alphaBlend(
            accent.withValues(alpha: .055),
            theme.colorScheme.surface,
          ),
          selectedColor: accent.withValues(alpha: .21),
          checkmarkColor: accent,
          side: BorderSide(color: accent.withValues(alpha: .23)),
        ),
        inputDecorationTheme: theme.inputDecorationTheme.copyWith(
          focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(14),
            borderSide: BorderSide(color: accent, width: 1.8),
          ),
        ),
      ),
      child: Scaffold(appBar: appBar, body: body),
    );
  }
}

class ModeHeroCard extends StatefulWidget {
  const ModeHeroCard({
    super.key,
    required this.title,
    required this.subtitle,
    required this.action,
    required this.background,
    required this.tint,
    required this.illustration,
    required this.onTap,
  });
  final String title, subtitle, action;
  final Color background, tint;
  final CustomPainter illustration;
  final VoidCallback onTap;

  @override
  State<ModeHeroCard> createState() => _ModeHeroCardState();
}

class _ModeHeroCardState extends State<ModeHeroCard> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    return Card(
      color: widget.background.withValues(alpha: .96),
      shape: GlassBorder(dark: true, colored: true, radius: 24),
      elevation: 4,
      shadowColor: widget.background.withValues(alpha: .24),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () {
          HapticFeedback.selectionClick();
          widget.onTap();
        },
        onHighlightChanged: (value) => setState(() => _pressed = value),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
          child: LayoutBuilder(
            builder: (context, bounds) {
              final artSize = (bounds.maxWidth * .33).clamp(76, 136).toDouble();
              final showArt =
                  bounds.maxWidth >= 250 &&
                  MediaQuery.textScalerOf(context).scale(14) < 22;
              return Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          widget.title,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 21,
                            height: 1.15,
                            letterSpacing: -.5,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Text(
                          widget.subtitle,
                          style: const TextStyle(
                            color: Color(0xEBFFFFFF),
                            fontSize: 14,
                            height: 1.35,
                          ),
                        ),
                        const SizedBox(height: 16),
                        AnimatedScale(
                          scale: _pressed ? .96 : 1,
                          duration: MediaQuery.disableAnimationsOf(context)
                              ? Duration.zero
                              : const Duration(milliseconds: 120),
                          curve: Curves.easeOut,
                          child: DecoratedBox(
                            decoration: BoxDecoration(
                              gradient: LinearGradient(
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                                colors: [
                                  Color.lerp(widget.tint, Colors.white, .48)!,
                                  widget.tint.withValues(alpha: .94),
                                  widget.tint.withValues(alpha: .86),
                                ],
                              ),
                              boxShadow: const [
                                BoxShadow(
                                  color: Colors.black12,
                                  blurRadius: 6,
                                  offset: Offset(0, 3),
                                ),
                              ],
                              border: Border.all(color: Colors.white54),
                              borderRadius: BorderRadius.circular(22),
                            ),
                            child: Padding(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 13,
                                vertical: 11,
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Flexible(
                                    child: Text(
                                      widget.action,
                                      style: TextStyle(
                                        color: widget.background,
                                        fontSize: 14,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  Icon(
                                    Icons.arrow_forward_rounded,
                                    size: 18,
                                    color: widget.background,
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (showArt) ...[
                    const SizedBox(width: 6),
                    AnimatedSlide(
                      offset: _pressed ? const Offset(0, -.035) : Offset.zero,
                      duration: MediaQuery.disableAnimationsOf(context)
                          ? Duration.zero
                          : const Duration(milliseconds: 160),
                      curve: Curves.easeOut,
                      child: CustomPaint(
                        size: Size.square(artSize),
                        painter: widget.illustration,
                      ),
                    ),
                  ],
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

class PhotoGuide extends StatelessWidget {
  const PhotoGuide({super.key, required this.selfie, required this.onTap});
  final bool selfie;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final accent = selfie ? context.pharma.mode3Primary : colors.primary;
    return Material(
      borderRadius: BorderRadius.circular(14),
      color: accent.withValues(alpha: .12),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Icon(
                selfie
                    ? Icons.face_retouching_natural_outlined
                    : Icons.center_focus_strong_rounded,
                color: accent,
                size: 42,
              ),
              const SizedBox(height: 14),
              Text(
                selfie ? 'Add a front-facing photo' : 'Add a close-up photo',
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 18,
                  letterSpacing: -.35,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                selfie
                    ? 'Face the light and keep your whole face in view. Skip filters and heavy makeup.'
                    : 'Fill the frame with the area you want to check. Use daylight and turn off the flash.',
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: context.pharma.textMuted,
                  fontSize: 14,
                  height: 1.45,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

Color urgencyColorFor(BuildContext context, String urgency) {
  final p = context.pharma;
  return switch (urgency) {
    'emergency_immediate' => p.emergency,
    'urgent_care' => p.urgentCare,
    'pharmacist_or_gp' => p.pharmacist,
    _ => p.selfCare,
  };
}

IconData urgencyIconFor(String urgency) {
  return switch (urgency) {
    'emergency_immediate' => Icons.emergency_rounded,
    'urgent_care' => Icons.local_hospital_rounded,
    'pharmacist_or_gp' => Icons.medical_information_rounded,
    _ => Icons.verified_user_rounded,
  };
}

class UrgencyBannerCard extends StatelessWidget {
  const UrgencyBannerCard({
    super.key,
    required this.triage,
    required this.status,
  });

  final TriageGuidance triage;
  final String status;

  @override
  Widget build(BuildContext context) {
    final baseColor = urgencyColorFor(context, triage.urgency);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final cs = Theme.of(context).colorScheme;

    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        color: Color.alphaBlend(
          baseColor.withValues(alpha: isDark ? .16 : .07),
          cs.surface,
        ),
        border: Border.all(
          color: baseColor.withValues(alpha: 0.55),
          width: 1.5,
        ),
      ),
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: baseColor,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(
                  urgencyIconFor(triage.urgency),
                  color: Colors.white,
                  size: 24,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      prettifySnakeLabel(triage.urgency).toUpperCase(),
                      style: TextStyle(
                        color: baseColor,
                        fontSize: 11.5,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 0.6,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      triage.displayName,
                      style: TextStyle(
                        color: cs.onSurface,
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        height: 1.2,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              _PillBadge(
                label: _statusLabel(status),
                color: status == 'uncertain'
                    ? context.pharma.pharmacist
                    : baseColor,
                icon: status == 'uncertain'
                    ? Icons.help_outline_rounded
                    : Icons.auto_awesome_rounded,
              ),
              if (triage.contagious != null)
                _PillBadge(
                  label: triage.contagious!
                      ? 'Potentially Contagious'
                      : 'Not Contagious',
                  color: triage.contagious!
                      ? context.pharma.urgentCare
                      : context.pharma.selfCare,
                  icon: triage.contagious!
                      ? Icons.masks_rounded
                      : Icons.check_circle_outline_rounded,
                ),
              if (triage.urgencyEscalated)
                _PillBadge(
                  label: 'Escalated by Red Flags',
                  color: context.pharma.emergency,
                  icon: Icons.priority_high_rounded,
                ),
            ],
          ),
          if (triage.contagiousNote.isNotEmpty) ...[
            const SizedBox(height: 10),
            Text(
              triage.contagiousNote,
              style: TextStyle(
                color: cs.onSurface.withValues(alpha: 0.85),
                fontSize: 13,
                height: 1.35,
              ),
            ),
          ],
        ],
      ),
    );
  }

  String _statusLabel(String s) => switch (s) {
    'confident' => 'High Model Confidence',
    'moderate_confidence' => 'Moderate Confidence',
    'emergency_override' => 'Emergency Safety Override',
    _ => 'Uncertain (<60% Cutoff)',
  };
}

class _PillBadge extends StatelessWidget {
  const _PillBadge({
    required this.label,
    required this.color,
    required this.icon,
  });

  final String label;
  final Color color;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: isDark ? 0.22 : 0.14),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: color.withValues(alpha: 0.45)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: color),
          const SizedBox(width: 5),
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 12,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class DifferentialProbCard extends StatelessWidget {
  const DifferentialProbCard({
    super.key,
    required this.title,
    required this.items,
    required this.accentColor,
  });

  final String title;
  final List<TopPrediction> items;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) return const SizedBox.shrink();
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;

    return Card(
      color: Color.alphaBlend(
        accentColor.withValues(alpha: .065),
        Theme.of(context).cardTheme.color ??
            Theme.of(context).colorScheme.surface,
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.analytics_rounded, color: accentColor, size: 20),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            ...items.asMap().entries.map((entry) {
              final idx = entry.key;
              final item = entry.value;
              final pct = (item.probability * 100).clamp(0.0, 100.0);
              final barColor = idx == 0
                  ? accentColor
                  : accentColor.withValues(alpha: idx == 1 ? 0.65 : 0.42);
              return Padding(
                padding: EdgeInsets.only(
                  bottom: idx == items.length - 1 ? 0 : 12,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            prettifySnakeLabel(item.label),
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: idx == 0
                                  ? FontWeight.w700
                                  : FontWeight.w500,
                              color: cs.onSurface,
                            ),
                          ),
                        ),
                        Text(
                          '${pct.toStringAsFixed(1)}%',
                          style: TextStyle(
                            fontSize: 13.5,
                            fontWeight: FontWeight.w700,
                            color: idx == 0 ? accentColor : pharma.textMuted,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: ExcludeSemantics(
                        child: TweenAnimationBuilder<double>(
                          tween: Tween(
                            begin: 0.0,
                            end: item.probability.clamp(0.0, 1.0),
                          ),
                          curve: Curves.easeOutCubic,
                          duration: MediaQuery.disableAnimationsOf(context)
                              ? Duration.zero
                              : const Duration(milliseconds: 420),
                          builder: (_, value, _) => LinearProgressIndicator(
                            value: value,
                            minHeight: 8,
                            backgroundColor: cs.surfaceContainerHigh,
                            valueColor: AlwaysStoppedAnimation<Color>(barColor),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }
}

class SafetyGuidance extends StatelessWidget {
  const SafetyGuidance({super.key, required this.triage});

  final TriageGuidance triage;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    return Column(
      children: [
        if (triage.redFlags.isNotEmpty) ...[
          _BulletCard(
            title: 'When to Seek Urgent Care',
            icon: Icons.warning_amber_rounded,
            accent: pharma.urgentCare,
            items: triage.redFlags,
          ),
          const SizedBox(height: 12),
        ],
        if (triage.cautions.isNotEmpty) ...[
          _BulletCard(
            title: 'Important Cautions',
            icon: Icons.info_outline_rounded,
            accent: pharma.pharmacist,
            items: triage.cautions,
          ),
          const SizedBox(height: 12),
        ],
      ],
    );
  }
}

class TriageGuidanceCards extends StatelessWidget {
  const TriageGuidanceCards({
    super.key,
    required this.triage,
    this.includeSafety = true,
  });

  final TriageGuidance triage;
  final bool includeSafety;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    return Column(
      children: [
        if (includeSafety) SafetyGuidance(triage: triage),
        if (triage.firstAidAndCare.isNotEmpty) ...[
          _BulletCard(
            title: 'First Aid & Safe Care',
            icon: Icons.healing_rounded,
            accent: pharma.mode2Primary,
            items: triage.firstAidAndCare,
            collapsible: true,
          ),
          const SizedBox(height: 12),
        ],
        if (triage.otcGuidance.isNotEmpty) ...[
          _BulletCard(
            title: 'Over-the-Counter Guidance',
            icon: Icons.medication_rounded,
            accent: pharma.mode1Primary,
            items: triage.otcGuidance,
            collapsible: true,
          ),
          const SizedBox(height: 12),
        ],
        if (triage.doNotDo.isNotEmpty) ...[
          _BulletCard(
            title: 'What NOT To Do',
            icon: Icons.block_rounded,
            accent: pharma.emergency,
            items: triage.doNotDo,
            highlighted: true,
          ),
          const SizedBox(height: 12),
        ],
        PharmaDisclaimerFooter(text: triage.disclaimer),
      ],
    );
  }
}

class _BulletCard extends StatelessWidget {
  const _BulletCard({
    required this.title,
    required this.icon,
    required this.accent,
    required this.items,
    this.highlighted = false,
    this.collapsible = false,
  });

  final String title;
  final IconData icon;
  final Color accent;
  final List<String> items;
  final bool highlighted, collapsible;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final header = Row(
      children: [
        Container(
          padding: const EdgeInsets.all(7),
          decoration: BoxDecoration(
            color: accent.withValues(alpha: 0.16),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Icon(icon, size: 18, color: accent),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            title,
            style: TextStyle(
              fontSize: 15.5,
              fontWeight: FontWeight.w700,
              color: highlighted ? accent : cs.onSurface,
            ),
          ),
        ),
      ],
    );
    return Container(
      decoration: BoxDecoration(
        color: highlighted
            ? accent.withValues(alpha: isDark ? 0.14 : 0.08)
            : cs.surfaceContainer,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: highlighted
              ? accent.withValues(alpha: 0.45)
              : context.pharma.borderSubtle,
        ),
      ),
      padding: const EdgeInsets.all(16),
      child: Builder(
        builder: (_) {
          final contents = Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (!collapsible) header,
              const SizedBox(height: 12),
              ...items.map(
                (text) => Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        margin: const EdgeInsets.only(top: 6),
                        width: 6,
                        height: 6,
                        decoration: BoxDecoration(
                          color: accent,
                          shape: BoxShape.circle,
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          text,
                          style: TextStyle(
                            fontSize: 14,
                            height: 1.4,
                            color: cs.onSurface.withValues(alpha: 0.92),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          );
          if (!collapsible) return contents;
          return ExpansionTile(
            title: header,
            tilePadding: EdgeInsets.zero,
            shape: const Border(),
            collapsedShape: const Border(),
            children: [contents],
          );
        },
      ),
    );
  }
}

class QualityRetakeCard extends StatelessWidget {
  const QualityRetakeCard({
    super.key,
    required this.quality,
    required this.onRetake,
    this.irrelevant = false,
  });

  final bool irrelevant;
  final ImageQualityReport quality;
  final VoidCallback onRetake;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Container(
      decoration: BoxDecoration(
        color: pharma.urgentCare.withValues(alpha: isDark ? 0.16 : 0.08),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: pharma.urgentCare.withValues(alpha: 0.5)),
      ),
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: pharma.urgentCare,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Icon(
                  Icons.camera_enhance_rounded,
                  color: Colors.white,
                  size: 24,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      irrelevant ? 'SCAN STOPPED' : 'CLEARER PHOTO NEEDED',
                      style: TextStyle(
                        color: pharma.urgentCare,
                        fontSize: 11.5,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 0.6,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      irrelevant
                          ? 'Irrelevant image'
                          : 'Quick Retake Checklist',
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          if (irrelevant)
            const Text('Please upload a clear close-up of the affected skin.')
          else ...[
            ...quality.blockingReasons.map(
              (reason) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      Icons.error_outline_rounded,
                      size: 18,
                      color: pharma.urgentCare,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        reason,
                        style: TextStyle(
                          fontSize: 14,
                          height: 1.35,
                          color: cs.onSurface,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _StatBadge(
                  label: 'Size',
                  value: '${quality.width}x${quality.height}',
                ),
                _StatBadge(
                  label: 'Sharpness',
                  value: quality.blurScore.toStringAsFixed(0),
                ),
                _StatBadge(
                  label: 'Brightness',
                  value: quality.meanBrightness.toStringAsFixed(0),
                ),
              ],
            ),
          ],
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: onRetake,
              style: FilledButton.styleFrom(
                backgroundColor: pharma.urgentCare,
                foregroundColor: Colors.white,
              ),
              icon: const Icon(Icons.photo_camera_rounded),
              label: Text(
                irrelevant
                    ? 'Choose another photo'
                    : 'Retake / Choose Clearer Photo',
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StatBadge extends StatelessWidget {
  const _StatBadge({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: cs.surfaceContainer,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: context.pharma.borderSubtle),
      ),
      child: Text(
        '$label: $value',
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: context.pharma.textMuted,
        ),
      ),
    );
  }
}

class GradCamViewerCard extends StatefulWidget {
  const GradCamViewerCard({
    super.key,
    required this.originalBytes,
    required this.gradcamBytes,
    required this.accentColor,
    required this.caption,
  });

  final Uint8List originalBytes;
  final Uint8List gradcamBytes;
  final Color accentColor;
  final String caption;

  @override
  State<GradCamViewerCard> createState() => _GradCamViewerCardState();
}

class _GradCamViewerCardState extends State<GradCamViewerCard> {
  bool _showHeatmap = true;
  double _strength = 1;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final pharma = context.pharma;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 10,
              runSpacing: 10,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.visibility_rounded,
                      color: widget.accentColor,
                      size: 20,
                    ),
                    const SizedBox(width: 8),
                    const Flexible(
                      child: Text(
                        'Where the AI Focused',
                        style: TextStyle(
                          fontSize: 15.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
                SegmentedButton<bool>(
                  segments: const [
                    ButtonSegment(value: true, label: Text('Heatmap')),
                    ButtonSegment(value: false, label: Text('Original')),
                  ],
                  selected: {_showHeatmap},
                  onSelectionChanged: (s) {
                    setState(() => _showHeatmap = s.first);
                  },
                  style: const ButtonStyle(
                    visualDensity: VisualDensity.compact,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: AspectRatio(
                aspectRatio: 1,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    // Match the 1.12x center crop in services/gradcam_utils.py.
                    ClipRect(
                      child: Transform.scale(
                        scale: 1.12,
                        child: Image.memory(
                          widget.originalBytes,
                          fit: BoxFit.cover,
                        ),
                      ),
                    ),
                    if (_showHeatmap)
                      Opacity(
                        opacity: _strength,
                        child: Image.memory(
                          widget.gradcamBytes,
                          fit: BoxFit.cover,
                        ),
                      ),
                    Positioned(
                      left: 10,
                      bottom: 10,
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(
                          _showHeatmap ? widget.caption : 'Model crop',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (_showHeatmap)
              Row(
                children: [
                  const Text('Overlay'),
                  Expanded(
                    child: Slider(
                      value: _strength,
                      semanticFormatterCallback: (v) =>
                          '${(100 * v).round()} percent overlay',
                      onChanged: (v) => setState(() => _strength = v),
                    ),
                  ),
                  Text('${(_strength * 100).round()}%'),
                ],
              ),
            const SizedBox(height: 8),
            Text(
              'Warm colors show regions that influenced this model view. They do not mark the boundaries or severity of a condition.',
              style: TextStyle(fontSize: 12.5, color: pharma.textMuted),
            ),
            if (cs.brightness == Brightness.dark) const SizedBox.shrink(),
          ],
        ),
      ),
    );
  }
}

class PharmaDisclaimerFooter extends StatelessWidget {
  const PharmaDisclaimerFooter({super.key, this.text});

  final String? text;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.health_and_safety_outlined,
            size: 18,
            color: pharma.textMuted,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              text ?? 'Informational health screening & OTC safety education only — not a medical diagnosis.',
              style: TextStyle(
                fontSize: 12,
                height: 1.35,
                color: pharma.textMuted,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

String formatScanTimestamp(String iso) {
  final dt = DateTime.tryParse(iso)?.toLocal();
  if (dt == null) return '';
  final h = dt.hour % 12 == 0 ? 12 : dt.hour % 12;
  final m = dt.minute.toString().padLeft(2, '0');
  final ampm = dt.hour >= 12 ? 'PM' : 'AM';
  return '${dt.day}/${dt.month}/${dt.year} • $h:$m $ampm';
}

class FusionComparisonCard extends StatelessWidget {
  const FusionComparisonCard({super.key, required this.fusion});

  final FusionSummary fusion;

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
                Icon(Icons.merge_type_rounded, color: pharma.mode1Primary),
                const SizedBox(width: 8),
                const Expanded(
                  child: Text(
                    'Photo + Symptom Summary',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color:
                        (fusion.agreement ? pharma.selfCare : pharma.pharmacist)
                            .withValues(alpha: 0.16),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    fusion.agreement
                        ? 'Visual + Symptoms Agree'
                        : 'Combined Weighted View',
                    style: TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                      color: fusion.agreement
                          ? pharma.selfCare
                          : pharma.pharmacist,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _MiniCompareTile(
                    label: 'Photo Top-1',
                    value: prettifySnakeLabel(fusion.visualTop1?.label ?? '-'),
                    color: pharma.mode2Primary,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: _MiniCompareTile(
                    label: 'Symptom Top-1',
                    value: prettifySnakeLabel(fusion.symptomTop1?.label ?? '-'),
                    color: pharma.mode1Primary,
                  ),
                ),
              ],
            ),
            if (fusion.fusedTop3.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                'Fused Ranking',
                style: TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: pharma.textMuted,
                ),
              ),
              const SizedBox(height: 6),
              ...fusion.fusedTop3.map(
                (item) => Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Text(
                          prettifySnakeLabel(item.label),
                          style: TextStyle(
                            fontSize: 13.5,
                            fontWeight: FontWeight.w600,
                            color: cs.onSurface,
                          ),
                        ),
                      ),
                      Text(
                        '${(item.fusedScore * 100).toStringAsFixed(1)}%',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: pharma.mode2Primary,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _MiniCompareTile extends StatelessWidget {
  const _MiniCompareTile({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(11),
      decoration: BoxDecoration(
        color: cs.surfaceContainerLow,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: context.pharma.borderSubtle),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: TextStyle(
              fontSize: 11.5,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
          const SizedBox(height: 3),
          Text(
            value,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
          ),
        ],
      ),
    );
  }
}

class SkincareTraitsCard extends StatelessWidget {
  const SkincareTraitsCard({
    super.key,
    required this.traits,
    this.activeGradcamTrait,
    this.onTapTrait,
  });

  final List<Mode3Trait> traits;
  final String? activeGradcamTrait;
  final ValueChanged<String>? onTapTrait;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final cs = Theme.of(context).colorScheme;
    final sorted = List<Mode3Trait>.from(traits)
      ..sort((a, b) => b.probability.compareTo(a.probability));

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.face_rounded, color: pharma.mode3Primary, size: 20),
                const SizedBox(width: 8),
                const Expanded(
                  child: Text(
                    'Detected Facial Traits',
                    style: TextStyle(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
            if (onTapTrait != null) ...[
              const SizedBox(height: 4),
              Text(
                'Tap any trait chip to inspect its AI focus heatmap',
                style: TextStyle(fontSize: 12, color: pharma.textMuted),
              ),
            ],
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: sorted.map((t) {
                final isFocus = activeGradcamTrait == t.trait;
                final accent = t.detected
                    ? pharma.mode3Primary
                    : pharma.textMuted;
                return ActionChip(
                  onPressed: onTapTrait != null
                      ? () => onTapTrait!(t.trait)
                      : null,
                  backgroundColor: t.detected
                      ? pharma.mode3Primary.withValues(alpha: 0.16)
                      : cs.surfaceContainerLow,
                  side: BorderSide(
                    color: isFocus
                        ? pharma.mode3Secondary
                        : (t.detected
                              ? pharma.mode3Primary.withValues(alpha: 0.45)
                              : pharma.borderSubtle),
                    width: isFocus ? 1.8 : 1,
                  ),
                  label: Text(
                    '${t.displayName} ${(t.probability * 100).toStringAsFixed(0)}%',
                    style: TextStyle(
                      fontSize: 12.5,
                      fontWeight: t.detected
                          ? FontWeight.w700
                          : FontWeight.w500,
                      color: t.detected ? accent : pharma.textMuted,
                    ),
                  ),
                );
              }).toList(),
            ),
          ],
        ),
      ),
    );
  }
}

class SkincareRoutineCardsView extends StatelessWidget {
  const SkincareRoutineCardsView({
    super.key,
    required this.routine,
    this.isSaved = false,
    this.onSave,
    this.onRemoveSaved,
  });

  final SkincareRoutine routine;
  final bool isSaved;
  final VoidCallback? onSave;
  final VoidCallback? onRemoveSaved;

  @override
  Widget build(BuildContext context) {
    final pharma = context.pharma;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final amAccent = isDark ? const Color(0xFFFFC463) : const Color(0xFF925307);
    final pmAccent = isDark ? const Color(0xFFC9B9FF) : const Color(0xFF62469B);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (routine.safetyWarnings.isNotEmpty) ...[
          _AlertStrip(
            title: 'Safety Filters Applied',
            icon: Icons.verified_user_rounded,
            color: pharma.pharmacist,
            lines: routine.safetyWarnings,
          ),
          const SizedBox(height: 12),
        ],
        if (routine.activeConflictsResolved.isNotEmpty) ...[
          _AlertStrip(
            title: 'Ingredient Conflicts Separated',
            icon: Icons.compare_arrows_rounded,
            color: pharma.mode3Secondary,
            lines: routine.activeConflictsResolved,
          ),
          const SizedBox(height: 12),
        ],

        // AM Routine Card
        Container(
          decoration: BoxDecoration(
            color: isDark ? const Color(0xFF2E271D) : const Color(0xFFFFF6E3),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(
              color: amAccent.withValues(alpha: isDark ? 0.45 : 0.55),
            ),
          ),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(9),
                    decoration: BoxDecoration(
                      color: amAccent.withValues(alpha: 0.18),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Icon(
                      Icons.wb_sunny_rounded,
                      color: amAccent,
                      size: 22,
                    ),
                  ),
                  const SizedBox(width: 10),
                  const Text(
                    'AM Morning Routine',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _StepRow(
                step: '1',
                label: 'Cleanse',
                value: routine.amRoutine.step1Cleanse,
                accent: amAccent,
              ),
              _ActivesRow(
                step: '2',
                label: 'Treat (Actives)',
                actives: routine.amRoutine.step2Actives,
                accent: amAccent,
              ),
              _StepRow(
                step: '3',
                label: 'Moisturize',
                value: routine.amRoutine.step3Moisturize,
                accent: amAccent,
              ),
              _StepRow(
                step: '4',
                label: 'Sun Protection',
                value: routine.amRoutine.step4Protect,
                accent: amAccent,
                isLast: true,
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // PM Routine Card
        Container(
          decoration: BoxDecoration(
            color: isDark ? const Color(0xFF282332) : const Color(0xFFF4EFFF),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(color: pmAccent.withValues(alpha: 0.5)),
          ),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(9),
                    decoration: BoxDecoration(
                      color: pmAccent.withValues(alpha: 0.18),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Icon(
                      Icons.nights_stay_rounded,
                      color: pmAccent,
                      size: 22,
                    ),
                  ),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'PM Evening Routine',
                      style: TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 9,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: pmAccent.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      prettifySnakeLabel(routine.pmRoutine.step2Schedule.mode),
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: pmAccent,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _StepRow(
                step: '1',
                label: 'Cleanse',
                value: routine.pmRoutine.step1Cleanse,
                accent: pmAccent,
              ),
              if (routine.pmRoutine.step2Schedule.isAlternating) ...[
                _NightScheduleCard(
                  title: 'Night A (Evenings 1, 3, 5)',
                  actives: routine.pmRoutine.step2Schedule.nightA,
                  accent: pmAccent,
                ),
                const SizedBox(height: 8),
                _NightScheduleCard(
                  title: 'Night B (Evenings 2, 4, 6)',
                  actives: routine.pmRoutine.step2Schedule.nightB,
                  accent: pmAccent,
                ),
                const SizedBox(height: 10),
              ] else
                _ActivesRow(
                  step: '2',
                  label: 'Evening Actives',
                  actives: routine.pmRoutine.step2Schedule.nightA,
                  accent: pmAccent,
                ),
              if (routine.pmRoutine.step2Schedule.note.isNotEmpty) ...[
                Text(
                  routine.pmRoutine.step2Schedule.note,
                  style: TextStyle(
                    fontSize: 12.5,
                    color: pharma.textMuted,
                    height: 1.35,
                  ),
                ),
                const SizedBox(height: 10),
              ],
              _StepRow(
                step: '3',
                label: 'Moisturize',
                value: routine.pmRoutine.step3Moisturize,
                accent: pmAccent,
                isLast: true,
              ),
            ],
          ),
        ),
        if (onSave != null || onRemoveSaved != null) ...[
          const SizedBox(height: 14),
          if (onSave != null)
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                onPressed: onSave,
                icon: Icon(
                  isSaved
                      ? Icons.bookmark_added_rounded
                      : Icons.bookmark_add_rounded,
                ),
                label: Text(
                  isSaved ? 'Saved on Device' : 'Save Routine Locally',
                ),
              ),
            ),
          if (onRemoveSaved != null) ...[
            if (onSave != null) const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: TextButton.icon(
                onPressed: onRemoveSaved,
                icon: const Icon(Icons.delete_outline_rounded, size: 18),
                label: const Text('Remove Saved Routine'),
              ),
            ),
          ],
        ],
        const SizedBox(height: 12),
        PharmaDisclaimerFooter(text: routine.disclaimer),
      ],
    );
  }
}

class _AlertStrip extends StatelessWidget {
  const _AlertStrip({
    required this.title,
    required this.icon,
    required this.color,
    required this.lines,
  });

  final String title;
  final IconData icon;
  final Color color;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: color.withValues(alpha: isDark ? 0.16 : 0.09),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: color.withValues(alpha: 0.45)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 18, color: color),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  title,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    color: color,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          ...lines.map(
            (l) => Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                '• $l',
                style: const TextStyle(fontSize: 13, height: 1.35),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StepRow extends StatelessWidget {
  const _StepRow({
    required this.step,
    required this.label,
    required this.value,
    required this.accent,
    this.isLast = false,
  });

  final String step;
  final String label;
  final String value;
  final Color accent;
  final bool isLast;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(bottom: isLast ? 0 : 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(
            radius: 12,
            backgroundColor: accent.withValues(alpha: 0.18),
            child: Text(
              step,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w800,
                color: accent,
              ),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: context.pharma.textMuted,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  value,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ActivesRow extends StatelessWidget {
  const _ActivesRow({
    required this.step,
    required this.label,
    required this.actives,
    required this.accent,
  });

  final String step;
  final String label;
  final List<ActiveIngredientStep> actives;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(
            radius: 12,
            backgroundColor: accent.withValues(alpha: 0.18),
            child: Text(
              step,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w800,
                color: accent,
              ),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: context.pharma.textMuted,
                  ),
                ),
                const SizedBox(height: 6),
                if (actives.isEmpty)
                  const Text('None needed', style: TextStyle(fontSize: 13.5))
                else
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: actives
                        .map(
                          (a) => Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 10,
                              vertical: 6,
                            ),
                            decoration: BoxDecoration(
                              color: accent.withValues(alpha: 0.15),
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(
                                color: accent.withValues(alpha: 0.4),
                              ),
                            ),
                            child: Text(
                              '${a.ingredient} (${a.concentration})',
                              style: TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                                color: accent,
                              ),
                            ),
                          ),
                        )
                        .toList(),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _NightScheduleCard extends StatelessWidget {
  const _NightScheduleCard({
    required this.title,
    required this.actives,
    required this.accent,
  });

  final String title;
  final List<ActiveIngredientStep> actives;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: cs.surfaceContainerLow,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: accent.withValues(alpha: 0.4)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: TextStyle(
              fontSize: 12.5,
              fontWeight: FontWeight.w800,
              color: accent,
            ),
          ),
          const SizedBox(height: 6),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: actives
                .map(
                  (a) =>
                      Chip(label: Text('${a.ingredient} (${a.concentration})')),
                )
                .toList(),
          ),
        ],
      ),
    );
  }
}
