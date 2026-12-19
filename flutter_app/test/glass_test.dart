import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pharmasafe_app/theme/app_theme.dart';
import 'package:pharmasafe_app/widgets/pharma_widgets.dart';

void main() {
  for (final theme in [AppTheme.darkTheme(), AppTheme.lightTheme()]) {
    testWidgets('Glass header and sheet in ${theme.brightness}', (
      tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: Builder(
            builder: (context) => SectionScaffold(
              accent: theme.colorScheme.primary,
              appBar: AppBar(
                title: const Text('Title'),
                flexibleSpace: const GlassHeader(),
              ),
              body: ListView(
                padding: sectionInsets(context, 8),
                children: [
                  TextButton(
                    onPressed: () => showGlassSheet<void>(
                      context: context,
                      builder: (_) =>
                          const ListTile(title: Text('Choose photo')),
                    ),
                    child: const Text('Open'),
                  ),
                  const SizedBox(height: 1400),
                ],
              ),
            ),
          ),
        ),
      );
      final header = find.byType(GlassHeader);
      expect(
        tester.getTopLeft(find.byType(TextButton)).dy,
        greaterThan(tester.getBottomLeft(header).dy),
      );
      expect(
        tester.getTopLeft(find.byType(ListView)).dy,
        greaterThanOrEqualTo(tester.getBottomLeft(find.byType(AppBar)).dy),
      );
      await tester.tap(find.text('Open'));
      await tester.pumpAndSettle();
      expect(find.text('Choose photo'), findsOneWidget);
      expect(find.byType(BackdropFilter), findsOneWidget);
      Navigator.pop(tester.element(find.text('Choose photo')));
      await tester.pumpAndSettle();
      final origin = tester.getTopLeft(header);
      await tester.drag(find.byType(ListView), const Offset(0, -180));
      await tester.pumpAndSettle();
      expect(tester.getTopLeft(header), origin);
      expect(
        tester.getTopLeft(find.byType(ListView)).dy,
        greaterThanOrEqualTo(tester.getBottomLeft(find.byType(AppBar)).dy),
      );
      expect(find.text('Title'), findsOneWidget);
    });
  }
}
