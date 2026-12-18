import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../widgets/pharma_widgets.dart';
import 'settings_screen.dart';
import 'history_screen.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final colors = Theme.of(context).colorScheme;
    final dark = colors.brightness == Brightness.dark;
    return SafeArea(
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 620),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 24),
            children: [
              Row(
                children: [
                  Icon(
                    Icons.health_and_safety_rounded,
                    color: colors.primary,
                    size: 32,
                  ),
                  const SizedBox(width: 6),
                  const Expanded(
                    child: Text(
                      'PharmaSafe',
                      style: TextStyle(
                        fontSize: 21,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.7,
                      ),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Scan history',
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const HistoryScreen()),
                    ),
                    icon: const Icon(Icons.history_rounded),
                  ),
                  IconButton(
                    tooltip: 'Settings',
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const SettingsScreen()),
                    ),
                    icon: const Icon(Icons.settings_outlined),
                  ),
                ],
              ),
              const SizedBox(height: 24),
              const Text(
                'How can we help today?',
                style: TextStyle(
                  fontSize: 27,
                  height: 1.14,
                  fontWeight: FontWeight.w700,
                  letterSpacing: -0.9,
                ),
              ),
              const SizedBox(height: 20),
              ModeHeroCard(
                title: 'Skin & Wound Photo Scan',
                subtitle: 'Check a spot, rash or wound with a close-up photo.',
                action: 'Start scan',
                background: dark
                    ? const Color(0xFF104740)
                    : const Color(0xFF07594F),
                tint: const Color(0xFFCAFAE5),
                illustration: const _SkinLens(),
                onTap: () => state.setTab(2),
              ),
              const SizedBox(height: 14),
              ModeHeroCard(
                title: 'Skincare & Face Routine',
                subtitle: 'Build a daily routine around your skin and goals.',
                action: 'Start routine',
                background: dark
                    ? const Color(0xFF562D42)
                    : const Color(0xFF763D56),
                tint: const Color(0xFFFFDFE8),
                illustration: const _Serum(),
                onTap: () => state.setTab(3),
              ),
              const SizedBox(height: 14),
              ModeHeroCard(
                title: 'Check Symptoms First',
                subtitle: 'Describe how you feel and see the next steps.',
                action: 'Check symptoms',
                background: dark
                    ? const Color(0xFF243C57)
                    : const Color(0xFF304F73),
                tint: const Color(0xFFD4EBFF),
                illustration: const _Clipboard(),
                onTap: () => state.setTab(1),
              ),
              const SizedBox(height: 20),
              const PharmaDisclaimerFooter(),
            ],
          ),
        ),
      ),
    );
  }
}

// A magnifier over three layers of skin, drawn on a 120-unit grid.
class _SkinLens extends CustomPainter {
  const _SkinLens();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / 120);
    final brush = Paint()..strokeCap = StrokeCap.round;
    const center = Offset(54, 51);
    canvas.drawCircle(center, 50, brush..color = const Color(0xFF247367));
    canvas.drawLine(
      const Offset(79, 78),
      const Offset(108, 107),
      brush
        ..color = const Color(0xFFA1DECA)
        ..strokeWidth = 17,
    );
    canvas.drawLine(
      const Offset(89, 88),
      const Offset(108, 107),
      brush
        ..color = const Color(0xFFE2FFF4)
        ..strokeWidth = 17,
    );
    canvas.drawCircle(center, 42, brush..color = const Color(0xFFE2FFF4));
    canvas.save();
    canvas.clipPath(
      Path()..addOval(Rect.fromCircle(center: center, radius: 36)),
    );
    canvas.drawPaint(brush..color = const Color(0xFF9ADBC5));
    for (final (offset, color) in const [
      (0.0, Color(0xFFFFD1AC)),
      (12.0, Color(0xFFE99478)),
      (24.0, Color(0xFFB45E55)),
    ]) {
      final layer = Path()
        ..moveTo(12, 48)
        ..cubicTo(41, 20, 61, 63, 96, 35)
        ..lineTo(96, 100)
        ..lineTo(12, 100)
        ..close();
      canvas.drawPath(layer.shift(Offset(0, offset)), brush..color = color);
    }
    for (final point in const [
      Offset(36, 47),
      Offset(48, 50),
      Offset(66, 54),
      Offset(78, 51),
    ]) {
      canvas.drawCircle(point, 1.6, brush..color = const Color(0xFF994F43));
    }
    canvas.restore();
    canvas.restore();
  }

  @override
  bool shouldRepaint(_SkinLens oldDelegate) => false;
}

class _Clipboard extends CustomPainter {
  const _Clipboard();
  @override
  void paint(Canvas c, Size size) {
    c.save();
    c.scale(size.width / 120);
    final p = Paint()
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    c.drawCircle(const Offset(60, 60), 51, p..color = const Color(0xFF47698D));
    void box(double x, double y, double w, double h, double r, Color color) =>
        c.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(x, y, w, h),
            Radius.circular(r),
          ),
          p..color = color,
        );
    box(17, 19, 65, 86, 9, const Color(0xFF91BDE5));
    box(22, 24, 55, 76, 5, const Color(0xFFF1F8FF));
    box(34, 14, 31, 13, 5, const Color(0xFF78AADA));
    box(44, 10, 11, 10, 5, const Color(0xFF78AADA));
    for (final y in [42.0, 58.0, 74.0]) {
      c.drawPath(
        Path()
          ..moveTo(29, y)
          ..relativeLineTo(3, 3)
          ..relativeLineTo(6, -7),
        p
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3
          ..color = const Color(0xFF19796F),
      );
      c.drawLine(
        Offset(45, y),
        Offset(61, y),
        p..color = const Color(0xFF9DBCD7),
      );
    }
    c.drawPath(
      Path()
        ..moveTo(75, 46)
        ..lineTo(70, 46)
        ..lineTo(70, 58)
        ..cubicTo(70, 79, 102, 79, 102, 58)
        ..lineTo(102, 46)
        ..lineTo(97, 46),
      p
        ..strokeWidth = 4
        ..color = const Color(0xFFD4EBFF),
    );
    c.drawPath(
      Path()
        ..moveTo(86, 74)
        ..lineTo(86, 87)
        ..cubicTo(86, 110, 52, 110, 52, 90),
      p
        ..color = const Color(0xFF102E4A)
        ..strokeWidth = 5,
    );
    c.drawCircle(const Offset(52, 88), 9, p..style = PaintingStyle.fill);
    c.drawCircle(const Offset(52, 88), 5, p..color = const Color(0xFF8FE3CF));
    c.restore();
  }

  @override
  bool shouldRepaint(_Clipboard oldDelegate) => false;
}

class _Serum extends CustomPainter {
  const _Serum();
  @override
  void paint(Canvas c, Size size) {
    c.save();
    c.scale(size.width / 120);
    final p = Paint()..strokeCap = StrokeCap.round;
    c.drawCircle(const Offset(60, 60), 51, p..color = const Color(0xFF95546F));
    c.drawPath(
      Path()
        ..moveTo(95, 88)
        ..quadraticBezierTo(77, 86, 77, 73)
        ..quadraticBezierTo(58, 79, 60, 61)
        ..lineTo(53, 57)
        ..quadraticBezierTo(64, 45, 63, 34)
        ..cubicTo(68, 11, 101, 18, 103, 37),
      p
        ..color = const Color(0xFFFFD7D6)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3,
    );
    c.drawPath(
      Path()
        ..moveTo(70, 44)
        ..quadraticBezierTo(76, 49, 82, 43)
        ..moveTo(61, 64)
        ..lineTo(68, 63)
        ..moveTo(82, 56)
        ..quadraticBezierTo(84, 66, 77, 73),
      p..strokeWidth = 2,
    );
    p.style = PaintingStyle.fill;
    void box(double x, double y, double w, double h, double r, Color color) =>
        c.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(x, y, w, h),
            Radius.circular(r),
          ),
          p..color = color,
        );
    box(28, 29, 13, 24, 7, const Color(0xFFFFF0EB));
    box(22, 45, 25, 16, 4, const Color(0xFFEBA58D));
    box(15, 57, 39, 50, 10, const Color(0xFFFFDFE8));
    box(19, 69, 31, 29, 5, const Color(0xFFF9B5BE));
    c.drawPath(
      Path()
        ..moveTo(34, 74)
        ..cubicTo(32, 79, 21, 90, 34, 92)
        ..cubicTo(47, 90, 36, 79, 34, 74),
      p..color = const Color(0xFF9D4563),
    );
    c.restore();
  }

  @override
  bool shouldRepaint(_Serum oldDelegate) => false;
}
