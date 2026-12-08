// Match the application's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lubna_entry/access_flow.dart';
import 'package:lubna_entry/auth.dart';
import 'package:lubna_entry/mock_auth.dart';
import 'package:lubna_entry/student_profile.dart';
import 'package:lubna_entry/wardrobe_screen.dart';

const roadmap = {
  'worlds': [
    {
      'id': 'discover_ai',
      'lessons': [
        {
          'id': 'ai-around-me',
          'title': 'الذكاء الاصطناعي حولك',
          'state': 'completed',
        },
        {
          'id': 'human-vs-ai',
          'title': 'الإنسان والذكاء الاصطناعي',
          'state': 'current',
        },
        {
          'id': 'responsible-ai',
          'title': 'الاستخدام المسؤول',
          'state': 'locked',
        },
      ],
    },
    {
      'id': 'visual_intelligence',
      'lessons': [
        {'id': 'pixel-lab', 'title': 'تجربة البكسل', 'state': 'completed'},
        {'id': 'next-vision', 'title': 'محطة لاحقة', 'state': 'unfinished'},
      ],
    },
  ],
};

void main() {
  test('only completed chapters grant their own reward', () {
    final result = completedChapterRewards(roadmap);
    expect(result.map((reward) => reward.name), [
      'بلّورة الاكتشاف',
      'منشور البكسل',
    ]);
    expect(result.map((reward) => reward.accessory), [
      'discovery-gem',
      'pixel-prism',
    ]);
  });

  testWidgets('wardrobe tries on an earned prop and offers edit and return', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(800, 660));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    ChapterReward? trial;
    var returned = false;
    var edited = false;
    await tester.pumpWidget(
      MaterialApp(
        locale: const Locale('ar'),
        supportedLocales: const [Locale('ar')],
        // ignore: deprecated_member_use
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        home: WardrobeScreen(
          initialReward: 'discover_ai/ai-around-me',
          request: (method, path, {body}) async {
            expect((method, path), ('GET', 'worlds'));
            return roadmap;
          },
          avatar: (reward) {
            trial = reward;
            return const SizedBox();
          },
          onBack: () => returned = true,
          onEdit: () => edited = true,
          onSignOut: () {},
          onSessionRejected: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('مكافآت المحطات'), findsOneWidget);
    expect(find.text('الإنسان والذكاء الاصطناعي'), findsNothing);
    expect(trial?.accessory, 'discovery-gem');
    await tester.tap(find.text('منشور البكسل'));
    await tester.pumpAndSettle();
    expect(trial?.accessory, 'pixel-prism');
    await tester.tap(find.text('إنهاء تجربة منشور البكسل'));
    await tester.pumpAndSettle();
    expect(trial, isNull);
    await tester.tap(find.text('تعديل رفيقي'));
    expect(edited, true);
    await tester.tap(find.text('رجوع'));
    expect(returned, true);
  });

  for (final skip in [false, true]) {
    test(
      'finishing interests opens the journey directly, skip=$skip',
      () async {
        final flow = AccessFlow(MockAuth(connect: () async {}))
          ..chooseRole(AccessRole.student);
        expect(await flow.submit('student', MockAuth.demoPassword, ''), true);
        flow.avatar.setColor(AvatarColor.light, '#80bafb');
        await flow.finishAvatar();
        flow.toggleInterest('الفضاء');
        await flow.completeInterests(skip: skip);
        expect(flow.screen, AccessScreen.studentHome);
        expect(flow.profile?.onboardingComplete, true);
        expect(flow.avatar.color(AvatarColor.light), '#80bafb');
        expect(flow.profile?.interests, skip ? isEmpty : contains('الفضاء'));
      },
    );
  }
}
