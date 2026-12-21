import 'dart:async';

import 'package:flutter/services.dart' show HapticFeedback;
import 'package:material_ui/material_ui.dart';

class ScanReset extends StatelessWidget {
  const ScanReset({super.key, required this.onPressed});
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    final compact =
        MediaQuery.sizeOf(context).width < 350 ||
        MediaQuery.textScalerOf(context).scale(14) > 17;
    if (compact) {
      return IconButton(
        tooltip: 'New scan',
        onPressed: onPressed,
        icon: const Icon(Icons.refresh_rounded),
      );
    }
    return TextButton.icon(
      onPressed: onPressed,
      icon: const Icon(Icons.refresh_rounded, size: 18),
      label: const Text('New scan'),
    );
  }
}

class AssessmentAction extends StatefulWidget {
  const AssessmentAction({
    super.key,
    required this.busy,
    required this.label,
    required this.activity,
    required this.icon,
    required this.onTap,
    this.error,
  });
  final String label, activity;
  final String? error;
  final bool busy;
  final IconData icon;
  final VoidCallback onTap;
  @override
  State<AssessmentAction> createState() => _AssessmentActionState();
}

class _AssessmentActionState extends State<AssessmentAction> {
  @override
  void didUpdateWidget(AssessmentAction oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.busy && !oldWidget.busy) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || !TickerMode.valuesOf(context).enabled || !widget.busy) {
          return;
        }
        Scrollable.ensureVisible(
          context,
          alignment: .12,
          duration: MediaQuery.disableAnimationsOf(context)
              ? Duration.zero
              : const Duration(milliseconds: 260),
          curve: Curves.easeOutCubic,
        );
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final error = widget.error;
    final retry =
        error != null &&
        RegExp(
          'connection|unavailable|timed out|longer than|reach PharmaSafe',
          caseSensitive: false,
        ).hasMatch(error);
    if (widget.busy) {
      return AnalysisProgress(label: widget.activity, icon: widget.icon);
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (error != null)
          Semantics(
            liveRegion: true,
            child: Container(
              padding: const EdgeInsets.all(16),
              margin: const EdgeInsets.only(bottom: 12),
              decoration: BoxDecoration(
                color: colors.error.withValues(alpha: .08),
                borderRadius: BorderRadius.circular(16),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    retry ? Icons.cloud_off_rounded : Icons.info_outline,
                    color: colors.error,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      error,
                      style: TextStyle(color: colors.onSurface, height: 1.45),
                    ),
                  ),
                ],
              ),
            ),
          ),
        FilledButton.icon(
          onPressed: () {
            FocusManager.instance.primaryFocus?.unfocus();
            HapticFeedback.selectionClick();
            widget.onTap();
          },
          icon: Icon(retry ? Icons.refresh_rounded : widget.icon),
          label: Text(
            retry ? 'Try again' : widget.label,
            textAlign: TextAlign.center,
          ),
        ),
      ],
    );
  }
}

class AnalysisProgress extends StatefulWidget {
  const AnalysisProgress({super.key, required this.label, required this.icon});
  final String label;
  final IconData icon;
  @override
  State<AnalysisProgress> createState() => _AnalysisProgressState();
}

class _AnalysisProgressState extends State<AnalysisProgress>
    with SingleTickerProviderStateMixin {
  late final AnimationController sweep = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1450),
  );
  late final Timer delay;
  bool slow = false;
  @override
  void initState() {
    super.initState();
    delay = Timer(
      const Duration(seconds: 8),
      () => setState(() => slow = true),
    );
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      sweep.stop();
      sweep.value = .5;
    } else if (!sweep.isAnimating) {
      sweep.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    delay.cancel();
    sweep.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final message = slow
        ? 'Still waiting for a response. You don’t need to submit again.'
        : widget.label;
    return Semantics(
      liveRegion: true,
      label: message,
      excludeSemantics: true,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              SizedBox.square(
                dimension: 48,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    Icon(widget.icon, color: cs.primary, size: 28),
                    Icon(
                      Icons.crop_free_rounded,
                      color: cs.primary.withValues(alpha: .45),
                      size: 48,
                    ),
                    AnimatedBuilder(
                      animation: sweep,
                      builder: (_, child) => Align(
                        alignment: Alignment(
                          0,
                          Curves.easeInOut.transform(sweep.value) * 1.6 - .8,
                        ),
                        child: child,
                      ),
                      child: Container(height: 2, width: 38, color: cs.primary),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      message,
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    const SizedBox(height: 10),
                    for (final width in [1.0, .65])
                      Padding(
                        padding: const EdgeInsets.only(bottom: 5),
                        child: FractionallySizedBox(
                          widthFactor: width,
                          child: Container(
                            height: 6,
                            decoration: BoxDecoration(
                              color: cs.primary.withValues(alpha: .14),
                              borderRadius: BorderRadius.circular(8),
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class PhotoActions extends StatelessWidget {
  const PhotoActions({
    super.key,
    required this.camera,
    required this.gallery,
    this.selfie = false,
  });
  final VoidCallback? camera, gallery;
  final bool selfie;
  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, bounds) {
      final capture = FilledButton.icon(
        onPressed: camera,
        icon: Icon(
          selfie
              ? Icons.photo_camera_front_rounded
              : Icons.photo_camera_rounded,
        ),
        label: Text(selfie ? 'Selfie' : 'Camera'),
      );
      final select = OutlinedButton.icon(
        onPressed: gallery,
        icon: const Icon(Icons.photo_library_rounded),
        label: const Text('Gallery'),
      );
      if (bounds.maxWidth < 160 + MediaQuery.textScalerOf(context).scale(120)) {
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [capture, const SizedBox(height: 10), select],
        );
      }
      return Row(
        children: [
          Expanded(child: capture),
          const SizedBox(width: 10),
          Expanded(child: select),
        ],
      );
    },
  );
}
