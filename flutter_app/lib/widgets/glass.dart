import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

/// A narrow reflected edge, with no shading across the content area.
class GlassBorder extends RoundedRectangleBorder {
  GlassBorder({required bool dark, double radius = 20, this.colored = false})
    : super(
        borderRadius: BorderRadius.circular(radius),
        side: BorderSide(
          color: dark || colored ? Colors.white24 : Colors.black12,
        ),
      );

  final bool colored;

  @override
  void paint(Canvas canvas, Rect rect, {TextDirection? textDirection}) {
    if (rect.isEmpty) return;
    final edge = borderRadius.resolve(textDirection).toRRect(rect).deflate(.5);
    final shine = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1
      ..shader = ui.Gradient.linear(
        rect.topLeft,
        rect.bottomRight,
        [
          const Color(0x99FFFFFF),
          side.color,
          side.color.withValues(alpha: .08),
          side.color,
          const Color(0x66FFFFFF),
        ],
        const [0, .24, .56, .82, 1],
      );
    canvas.drawRRect(edge, shine);
    if (colored) {
      // A second, softer reflection just inside the curved upper edge.
      final reflection = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3
        ..shader = ui.Gradient.linear(rect.topCenter, rect.center, const [
          Color(0x20FFFFFF),
          Color(0x00FFFFFF),
        ]);
      canvas.drawRRect(edge.deflate(2), reflection);
    }
  }
}

class GlassHeader extends StatelessWidget {
  const GlassHeader({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final opaque = MediaQuery.highContrastOf(context);
    final pane = DecoratedBox(
      decoration: BoxDecoration(
        color: theme.scaffoldBackgroundColor.withValues(
          alpha: opaque ? 1 : .84,
        ),
        border: Border(
          bottom: BorderSide(color: theme.dividerColor, width: .5),
        ),
      ),
    );
    return ClipRect(
      child: opaque
          ? pane
          : BackdropFilter(
              filter: ui.ImageFilter.blur(sigmaX: 12, sigmaY: 12),
              child: pane,
            ),
    );
  }
}

EdgeInsets sectionInsets(BuildContext context, double gap) =>
    EdgeInsets.fromLTRB(
      16,
      MediaQuery.paddingOf(context).top + kToolbarHeight + gap,
      16,
      32,
    );

Future<T?> showGlassSheet<T>({
  required BuildContext context,
  required WidgetBuilder builder,
  bool useSafeArea = false,
  bool isScrollControlled = false,
  bool showDragHandle = false,
}) {
  return showModalBottomSheet<T>(
    context: context,
    useSafeArea: useSafeArea,
    isScrollControlled: isScrollControlled,
    backgroundColor: Colors.transparent,
    elevation: 0,
    builder: (context) {
      final theme = Theme.of(context);
      final opaque = MediaQuery.highContrastOf(context);
      final content = Material(
        color: theme.colorScheme.surface.withValues(alpha: opaque ? 1 : .89),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (showDragHandle)
              Container(
                width: 36,
                height: 4,
                margin: const EdgeInsets.symmetric(vertical: 14),
                decoration: BoxDecoration(
                  color: theme.colorScheme.onSurface.withValues(alpha: .35),
                  borderRadius: BorderRadius.circular(4),
                ),
              ),
            Flexible(child: builder(context)),
          ],
        ),
      );
      return ClipRRect(
        borderRadius: const BorderRadius.vertical(top: Radius.circular(26)),
        child: opaque
            ? content
            : BackdropFilter(
                filter: ui.ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                child: content,
              ),
      );
    },
  );
}
