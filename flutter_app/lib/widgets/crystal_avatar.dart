import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

class CrystalAvatar extends StatelessWidget {
  const CrystalAvatar({
    super.key,
    required this.accent,
    required this.icon,
    this.picture,
  });

  final Color accent;
  final IconData icon;
  final Uint8List? picture;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final contrast = MediaQuery.highContrastOf(context);
    final radius = BorderRadius.circular(13);
    return Container(
      width: 44,
      height: 44,
      decoration: BoxDecoration(
        borderRadius: radius,
        color: contrast ? Theme.of(context).colorScheme.surface : null,
        gradient: contrast
            ? null
            : LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                stops: const [0, .42, .72, 1],
                colors: [
                  accent.withValues(alpha: .19),
                  accent.withValues(alpha: .10),
                  accent.withValues(alpha: .13),
                  accent.withValues(alpha: .20),
                ],
              ),
      ),
      foregroundDecoration: BoxDecoration(
        borderRadius: radius,
        border: Border.all(
          color: contrast ? accent : accent.withValues(alpha: .18),
        ),
      ),
      child: ClipRRect(
        borderRadius: radius,
        child: picture != null
            ? Image.memory(picture!, fit: BoxFit.cover)
            : Stack(
                alignment: Alignment.center,
                children: [
                  if (!contrast)
                    Positioned(
                      top: -13,
                      left: -9,
                      right: -3,
                      height: 30,
                      child: Transform.rotate(
                        angle: -.18,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(30),
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [
                                Colors.white.withValues(
                                  alpha: dark ? .14 : .38,
                                ),
                                Colors.white.withValues(
                                  alpha: dark ? .02 : .10,
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  Icon(icon, color: accent, size: 22),
                ],
              ),
      ),
    );
  }
}
