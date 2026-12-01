import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/pharma_widgets.dart';
import 'settings_screen.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final pharma = context.pharma;

    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 28),
        children: [
          // Top Header Row
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    colors: [pharma.mode2Primary, pharma.mode1Primary],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Icon(
                  Icons.health_and_safety_rounded,
                  color: Colors.white,
                  size: 25,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'PharmaSafe',
                      style: TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        letterSpacing: -0.4,
                      ),
                    ),
                    Text(
                      'Visual Skin Health & Skincare AI',
                      style: TextStyle(
                        fontSize: 12.5,
                        color: pharma.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
              IconButton.filledTonal(
                tooltip: 'Settings',
                onPressed: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const SettingsScreen()),
                  );
                },
                icon: const Icon(Icons.tune_rounded),
              ),
            ],
          ),
          const SizedBox(height: 20),

          // Medical Skin Scan
          ModeHeroCard(
            badge: 'PHOTO SCAN + AI FOCUS',
            trailingTag: '17 Conditions',
            title: 'Skin & Wound Photo Scan',
            subtitle:
                'Take a close-up photo for AI screening, urgency triage, safe OTC info & Grad-CAM focus.',
            icon: Icons.document_scanner_rounded,
            gradientColors: [pharma.mode2Primary, pharma.mode2Secondary],
            onTap: () => state.setTab(2),
          ),
          const SizedBox(height: 12),

          // Symptom Checker
          ModeHeroCard(
            badge: 'NO PHOTO NEEDED',
            trailingTag: '30 Symptom Chips',
            title: 'Check Symptoms First',
            subtitle:
                'Tap quick symptom chips, screen red flags & get routed cleanly or combine with a photo.',
            icon: Icons.fact_check_rounded,
            gradientColors: [pharma.mode1Primary, pharma.mode1Secondary],
            onTap: () => state.setTab(1),
          ),
          const SizedBox(height: 12),

          // Skincare Studio
          ModeHeroCard(
            badge: 'AM / PM ROUTINE BUILDER',
            trailingTag: '9 Facial Traits',
            title: 'Skincare & Face Routine',
            subtitle:
                'Detect facial skin traits & get a conflict-free AM/PM routine with pregnancy filters.',
            icon: Icons.auto_awesome_rounded,
            gradientColors: [pharma.mode3Primary, pharma.mode3Secondary],
            onTap: () => state.setTab(3),
          ),
          const SizedBox(height: 20),

          const PharmaDisclaimerFooter(),
        ],
      ),
    );
  }
}
