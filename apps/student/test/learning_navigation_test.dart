// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lubna_entry/learning/learning_experience.dart';
import 'package:lubna_entry/learning/learning_gateway.dart';
import 'package:lubna_entry/learning/world_map.dart';
import 'package:lubna_entry/learning/world_theme.dart';

void main() {
  for (final size in [const Size(390, 844), const Size(1024, 1366)]) {
    testWidgets('five world maps fit and expose accessible nodes at $size', (
      tester,
    ) async {
      await tester.binding.setSurfaceSize(size);
      addTearDown(() => tester.binding.setSurfaceSize(null));
      final catalog = (await tester.runAsync(
        () => previewWorlds('GET', 'worlds'),
      ))!;
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(
        MaterialApp(
          locale: const Locale('ar'),
          supportedLocales: const [Locale('ar')],
          // ignore: deprecated_member_use
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          home: LearningExperience(
            request: (_, _, {body}) async => catalog,
            avatar: const SizedBox.expand(key: ValueKey('companion')),
            onExit: () {},
            onSessionRejected: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        Directionality.of(tester.element(find.text('رحلتي'))),
        TextDirection.rtl,
      );
      final worlds = <String, String>{
        'عالم الاكتشاف': 'الذكاء الاصطناعي حولك',
        'عالم الرؤية': 'كيف يرى الذكاء الاصطناعي؟',
        'عالم سر الكلام': 'سر الأنماط',
        'عالم المحقق الذكي': 'عالم البحار',
        'عالم الأوامر': 'نفس المهمة، أوامر مختلفة',
      };
      for (final title in worlds.keys) {
        expect(find.text(title).hitTestable(), findsOneWidget);
      }
      for (final entry in worlds.entries) {
        final island = find.text(entry.key);
        await tester.tap(island);
        await tester.pumpAndSettle();
        expect(
          find.bySemanticsLabel(RegExp(RegExp.escape(entry.value))),
          findsWidgets,
        );
        expect(find.byKey(const ValueKey('companion')), findsOneWidget);
        final map = tester.widget<WorldMap>(find.byType(WorldMap));
        final theme = WorldTheme.forId(map.world['id'] as String);
        expect(
          find.byKey(ValueKey('roadmap-prop-${theme.assetKey}-0')),
          findsOneWidget,
        );
        expect(
          find.byWidgetPredicate(
            (widget) =>
                widget is Image &&
                widget.image is AssetImage &&
                (widget.image as AssetImage).assetName == theme.island,
          ),
          findsNothing,
        );
        expect(tester.takeException(), isNull);
        await tester.tap(find.byTooltip('رجوع إلى الرحلة'));
        await tester.pumpAndSettle();
      }
      handle.dispose();
    });
  }
}
