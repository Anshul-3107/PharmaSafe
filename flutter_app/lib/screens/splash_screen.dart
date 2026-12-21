import 'package:material_ui/material_ui.dart';

class SplashScreen extends StatefulWidget {
  const SplashScreen({
    super.key,
    required this.initialize,
    required this.onReady,
  });
  final Future<void> Function() initialize;
  final VoidCallback onReady;

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final intro = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1050),
  );
  bool started = false, failed = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!started) {
      started = true;
      start();
    }
  }

  Future<void> start() async {
    final reduced = MediaQuery.disableAnimationsOf(context);
    try {
      await Future.wait<void>([
        Future.sync(widget.initialize),
        if (!reduced) intro.animateTo(.84).orCancel,
      ]);
      if (mounted && !reduced) await intro.forward().orCancel;
    } on TickerCanceled {
      return;
    } catch (_) {
      if (mounted) setState(() => failed = true);
      return;
    }
    if (mounted) widget.onReady();
  }

  @override
  void dispose() {
    intro.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final reduced = MediaQuery.disableAnimationsOf(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: failed
                ? Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.lock_outline_rounded,
                        size: 48,
                        color: colors.primary,
                      ),
                      const SizedBox(height: 16),
                      const Text(
                        'Private storage is unavailable. Unlock your device and try again.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: () {
                          intro.reset();
                          setState(() => failed = false);
                          start();
                        },
                        child: const Text('Retry'),
                      ),
                    ],
                  )
                : Semantics(
                    label: 'PharmaSafe',
                    excludeSemantics: true,
                    child: AnimatedBuilder(
                      animation: intro,
                      builder: (context, child) {
                        final t = reduced ? 1.0 : intro.value;
                        final reveal = const Interval(
                          .06,
                          .60,
                          curve: Curves.easeOutCubic,
                        ).transform(t);
                        final exit = reduced
                            ? 1.0
                            : 1 -
                                  const Interval(
                                    .84,
                                    1,
                                    curve: Curves.easeIn,
                                  ).transform(t);
                        return Opacity(
                          opacity: exit,
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Transform.translate(
                                offset: Offset(0, 31 * (1 - reveal)),
                                child: Icon(
                                  Icons.health_and_safety_rounded,
                                  color: colors.primary,
                                  size: 108,
                                ),
                              ),
                              const SizedBox(height: 12),
                              Opacity(
                                opacity: reveal,
                                child: Transform.translate(
                                  offset: Offset(0, 10 * (1 - reveal)),
                                  child: child,
                                ),
                              ),
                            ],
                          ),
                        );
                      },
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text.rich(
                          TextSpan(
                            text: 'Pharma',
                            children: [
                              TextSpan(
                                text: 'Safe',
                                style: TextStyle(color: colors.primary),
                              ),
                            ],
                          ),
                          style: TextStyle(
                            fontSize: 36,
                            fontWeight: FontWeight.w800,
                            letterSpacing: -1.4,
                            color: colors.onSurface,
                          ),
                        ),
                      ),
                    ),
                  ),
          ),
        ),
      ),
    );
  }
}
