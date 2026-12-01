import 'package:material_ui/material_ui.dart';

/// Custom semantic & mode-specific warm colors available on both Light and Dark themes.
@immutable
class PharmaColors extends ThemeExtension<PharmaColors> {
  const PharmaColors({
    required this.mode1Primary,
    required this.mode1Secondary,
    required this.mode2Primary,
    required this.mode2Secondary,
    required this.mode3Primary,
    required this.mode3Secondary,
    required this.selfCare,
    required this.pharmacist,
    required this.urgentCare,
    required this.emergency,
    required this.surfaceElevated,
    required this.borderSubtle,
    required this.textMuted,
  });

  final Color mode1Primary;
  final Color mode1Secondary;
  final Color mode2Primary;
  final Color mode2Secondary;
  final Color mode3Primary;
  final Color mode3Secondary;

  final Color selfCare;
  final Color pharmacist;
  final Color urgentCare;
  final Color emergency;

  final Color surfaceElevated;
  final Color borderSubtle;
  final Color textMuted;

  static const light = PharmaColors(
    mode1Primary: Color(0xFFB85A28), // Warm Terracotta
    mode1Secondary: Color(0xFFD1773E), // Honey Ochre
    mode2Primary: Color(0xFF246E5B), // Warm Botanical Sage
    mode2Secondary: Color(0xFF398872), // Soft Pine
    mode3Primary: Color(0xFF8F3F5C), // Warm Rosewood
    mode3Secondary: Color(0xFFB25972), // Dusty Berry
    selfCare: Color(0xFF2B8566),
    pharmacist: Color(0xFFC27419),
    urgentCare: Color(0xFFCC5624),
    emergency: Color(0xFFBF3B3B),
    surfaceElevated: Color(0xFFFFFFFF),
    borderSubtle: Color(0xFFE6E0D6), // Warm Stone 200
    textMuted: Color(0xFF5C564F), // Warm Charcoal 600
  );

  /// Warm neutral charcoal surfaces (ZERO bluish/navy tint).
  static const dark = PharmaColors(
    mode1Primary: Color(0xFFC26532), // Warm Terracotta
    mode1Secondary: Color(0xFFD88149), // Soft Amber
    mode2Primary: Color(0xFF2B7A65), // Warm Botanical Sage
    mode2Secondary: Color(0xFF3E9179), // Muted Eucalyptus
    mode3Primary: Color(0xFF9B4A68), // Warm Rosewood
    mode3Secondary: Color(0xFFBD647D), // Soft Berry
    selfCare: Color(0xFF47A683),
    pharmacist: Color(0xFFDF9A3B),
    urgentCare: Color(0xFFE67B48),
    emergency: Color(0xFFDE6666),
    surfaceElevated: Color(0xFF1D1B1A), // Warm charcoal
    borderSubtle: Color(0xFF322E2B), // Warm neutral border
    textMuted: Color(0xFFA8A199), // Warm Stone 400
  );

  @override
  PharmaColors copyWith({
    Color? mode1Primary,
    Color? mode1Secondary,
    Color? mode2Primary,
    Color? mode2Secondary,
    Color? mode3Primary,
    Color? mode3Secondary,
    Color? selfCare,
    Color? pharmacist,
    Color? urgentCare,
    Color? emergency,
    Color? surfaceElevated,
    Color? borderSubtle,
    Color? textMuted,
  }) {
    return PharmaColors(
      mode1Primary: mode1Primary ?? this.mode1Primary,
      mode1Secondary: mode1Secondary ?? this.mode1Secondary,
      mode2Primary: mode2Primary ?? this.mode2Primary,
      mode2Secondary: mode2Secondary ?? this.mode2Secondary,
      mode3Primary: mode3Primary ?? this.mode3Primary,
      mode3Secondary: mode3Secondary ?? this.mode3Secondary,
      selfCare: selfCare ?? this.selfCare,
      pharmacist: pharmacist ?? this.pharmacist,
      urgentCare: urgentCare ?? this.urgentCare,
      emergency: emergency ?? this.emergency,
      surfaceElevated: surfaceElevated ?? this.surfaceElevated,
      borderSubtle: borderSubtle ?? this.borderSubtle,
      textMuted: textMuted ?? this.textMuted,
    );
  }

  @override
  PharmaColors lerp(ThemeExtension<PharmaColors>? other, double t) {
    if (other is! PharmaColors) return this;
    return PharmaColors(
      mode1Primary: Color.lerp(mode1Primary, other.mode1Primary, t)!,
      mode1Secondary: Color.lerp(mode1Secondary, other.mode1Secondary, t)!,
      mode2Primary: Color.lerp(mode2Primary, other.mode2Primary, t)!,
      mode2Secondary: Color.lerp(mode2Secondary, other.mode2Secondary, t)!,
      mode3Primary: Color.lerp(mode3Primary, other.mode3Primary, t)!,
      mode3Secondary: Color.lerp(mode3Secondary, other.mode3Secondary, t)!,
      selfCare: Color.lerp(selfCare, other.selfCare, t)!,
      pharmacist: Color.lerp(pharmacist, other.pharmacist, t)!,
      urgentCare: Color.lerp(urgentCare, other.urgentCare, t)!,
      emergency: Color.lerp(emergency, other.emergency, t)!,
      surfaceElevated: Color.lerp(surfaceElevated, other.surfaceElevated, t)!,
      borderSubtle: Color.lerp(borderSubtle, other.borderSubtle, t)!,
      textMuted: Color.lerp(textMuted, other.textMuted, t)!,
    );
  }
}

class AppTheme {
  AppTheme._();

  // Warm Neutral Dark Palette — rich espresso-charcoal with zero blue cast
  static const Color darkBg = Color(0xFF0B0A09);
  static const Color darkSurface = Color(0xFF131211);
  static const Color darkSurfaceContainer = Color(0xFF1B1918);
  static const Color darkSurfaceContainerHigh = Color(0xFF23211F);
  static const Color darkOutline = Color(0xFF322E2B);

  // Warm Light Palette — soft ivory/linen surfaces with warm earthy accents
  static const Color lightBg = Color(0xFFFAF7F2);
  static const Color lightSurface = Color(0xFFFFFFFF);
  static const Color lightSurfaceContainer = Color(0xFFF3EFE8);
  static const Color lightOutline = Color(0xFFE6E0D6);

  static ThemeData lightTheme() {
    const scheme = ColorScheme.light(
      primary: Color(0xFF246E5B),
      onPrimary: Colors.white,
      primaryContainer: Color(0xFFDDF0E9),
      onPrimaryContainer: Color(0xFF113D31),
      secondary: Color(0xFF8F3F5C),
      onSecondary: Colors.white,
      secondaryContainer: Color(0xFFF7E4EA),
      onSecondaryContainer: Color(0xFF4F1D30),
      tertiary: Color(0xFFB85A28),
      onTertiary: Colors.white,
      tertiaryContainer: Color(0xFFFAE7DA),
      onTertiaryContainer: Color(0xFF5A270C),
      error: Color(0xFFBF3B3B),
      onError: Colors.white,
      surface: lightSurface,
      onSurface: Color(0xFF1C1917),
      surfaceContainerLowest: Color(0xFFFFFFFF),
      surfaceContainerLow: Color(0xFFFCF9F5),
      surfaceContainer: lightSurfaceContainer,
      surfaceContainerHigh: Color(0xFFEBE5DC),
      surfaceContainerHighest: Color(0xFFE3DCD1),
      outline: Color(0xFFD3CBC0),
      outlineVariant: lightOutline,
    );

    return _baseTheme(
      scheme: scheme,
      scaffoldBg: lightBg,
      cardColor: lightSurface,
      borderColor: lightOutline,
      navBg: lightSurface,
      pharmaColors: PharmaColors.light,
    );
  }

  static ThemeData darkTheme() {
    const scheme = ColorScheme.dark(
      primary: Color(0xFF47A683),
      onPrimary: Color(0xFF0A241B),
      primaryContainer: Color(0xFF1B4539),
      onPrimaryContainer: Color(0xFFC5EAE0),
      secondary: Color(0xFFBD647D),
      onSecondary: Color(0xFF2B0F19),
      secondaryContainer: Color(0xFF4F2334),
      onSecondaryContainer: Color(0xFFF5D4DE),
      tertiary: Color(0xFFD88149),
      onTertiary: Color(0xFF2E1405),
      tertiaryContainer: Color(0xFF592A12),
      onTertiaryContainer: Color(0xFFF9DEC9),
      error: Color(0xFFDE6666),
      onError: Color(0xFF3B0D0D),
      surface: darkSurface,
      onSurface: Color(0xFFF7F4F0),
      surfaceContainerLowest: Color(0xFF0B0A09),
      surfaceContainerLow: Color(0xFF131211),
      surfaceContainer: darkSurfaceContainer,
      surfaceContainerHigh: darkSurfaceContainerHigh,
      surfaceContainerHighest: Color(0xFF2B2825),
      outline: Color(0xFF45403B),
      outlineVariant: darkOutline,
    );

    return _baseTheme(
      scheme: scheme,
      scaffoldBg: darkBg,
      cardColor: darkSurfaceContainer,
      borderColor: darkOutline,
      navBg: darkSurface,
      pharmaColors: PharmaColors.dark,
    );
  }

  static ThemeData _baseTheme({
    required ColorScheme scheme,
    required Color scaffoldBg,
    required Color cardColor,
    required Color borderColor,
    required Color navBg,
    required PharmaColors pharmaColors,
  }) {
    final isDark = scheme.brightness == Brightness.dark;
    return ThemeData(
      useMaterial3: true,
      brightness: scheme.brightness,
      colorScheme: scheme,
      scaffoldBackgroundColor: scaffoldBg,
      canvasColor: scaffoldBg,
      extensions: [pharmaColors],
      appBarTheme: AppBarTheme(
        backgroundColor: scaffoldBg,
        foregroundColor: scheme.onSurface,
        elevation: 0,
        scrolledUnderElevation: 0,
        surfaceTintColor: Colors.transparent,
        centerTitle: false,
        titleTextStyle: TextStyle(
          color: scheme.onSurface,
          fontSize: 20,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.3,
        ),
      ),
      cardTheme: CardThemeData(
        color: cardColor,
        elevation: 0,
        surfaceTintColor: Colors.transparent,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: BorderSide(color: borderColor, width: 1),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: navBg,
        surfaceTintColor: Colors.transparent,
        indicatorColor: scheme.primary.withValues(alpha: isDark ? 0.22 : 0.14),
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        height: 70,
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: cardColor,
        surfaceTintColor: Colors.transparent,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: cardColor,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: isDark ? const Color(0xFF161413) : const Color(0xFFF5F1EB),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: borderColor),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: borderColor),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: scheme.primary, width: 1.8),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: isDark ? const Color(0xFF211E1C) : const Color(0xFFF3EFE8),
        selectedColor: scheme.primary.withValues(alpha: isDark ? 0.24 : 0.15),
        side: BorderSide(color: borderColor),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
        labelStyle: TextStyle(
          color: scheme.onSurface,
          fontSize: 13.5,
          fontWeight: FontWeight.w500,
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(48, 52),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          textStyle: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(48, 50),
          side: BorderSide(color: borderColor, width: 1.3),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
        ),
      ),
      dividerTheme: DividerThemeData(color: borderColor, thickness: 1),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: isDark ? const Color(0xFF292624) : const Color(0xFF1C1917),
        contentTextStyle: const TextStyle(color: Colors.white),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    );
  }
}

extension PharmaThemeX on BuildContext {
  PharmaColors get pharma =>
      Theme.of(this).extension<PharmaColors>() ?? PharmaColors.light;
}
