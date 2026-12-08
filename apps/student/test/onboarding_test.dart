import 'dart:async';

// The test exercises the prototype's bundled Material widgets.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lubna_entry/device_preview.dart';
import 'package:lubna_entry/main.dart';
import 'package:lubna_entry/auth.dart';
import 'package:lubna_entry/mock_auth.dart';

const avatarKey = ValueKey('test-avatar');

Widget testApp([
  void Function(Map<String, dynamic>)? onConfig,
  AuthGateway? auth,
]) => LubnaApp(
  auth: auth ?? MockAuth(connect: () async {}),
  avatarBuilder: (config) {
    onConfig?.call(config);
    return const SizedBox.expand(key: avatarKey);
  },
);

Future<void> tapText(WidgetTester tester, String text) async {
  if (text == 'أنا طالب' || text == 'أنا معلم') {
    await showRoles(tester);
  }
  final target = find.text(text);
  await tester.ensureVisible(target);
  await tester.tap(target);
  await tester.pumpAndSettle();
}

Future<void> showRoles(WidgetTester tester) async {
  if (find.text('يلّا نبدأ!').evaluate().isNotEmpty) {
    await tapText(tester, 'يلّا نبدأ!');
  }
}

Future<void> signInStudent(WidgetTester tester, String username) async {
  await tapText(tester, 'أنا طالب');
  final fields = find.byType(TextField);
  await tester.enterText(fields.at(0), username);
  await tester.enterText(fields.at(1), 'demo1234');
  await tapText(tester, 'تسجيل الدخول');
}

Future<void> back(WidgetTester tester) async {
  final target = find.byTooltip('رجوع');
  await tester.ensureVisible(target);
  await tester.tap(target);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'Arabic errors stay with their fields and password can be shown',
    (tester) async {
      await tester.pumpWidget(testApp());
      await tapText(tester, 'أنا طالب');
      await tapText(tester, 'تسجيل الدخول');
      final username = find.byType(TextField).at(0);
      final password = find.byType(TextField).at(1);
      expect(
        find.descendant(
          of: username,
          matching: find.text('أدخل اسم المستخدم.'),
        ),
        findsOneWidget,
      );
      expect(
        find.descendant(of: password, matching: find.text('أدخل كلمة المرور.')),
        findsOneWidget,
      );
      expect(tester.widget<TextField>(username).focusNode!.hasFocus, isTrue);
      await tester.ensureVisible(password);
      await tester.tap(find.byTooltip('إظهار كلمة المرور'));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(password).obscureText, isFalse);
      await tester.tap(find.byTooltip('إخفاء كلمة المرور'));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(password).obscureText, isTrue);

      await tester.enterText(username, 'student');
      await tester.enterText(password, 'wrong');
      await tapText(tester, 'تسجيل الدخول');
      expect(
        find.descendant(
          of: password,
          matching: find.text('تحقق من بيانات الدخول التجريبية.'),
        ),
        findsOneWidget,
      );
      await tapText(tester, 'طالب جديد؟');
      await tester.enterText(password, 'abcdefgh');
      final classroom = find.byType(TextField).at(2);
      await tester.enterText(classroom, 'LUBNA4');
      await tapText(tester, 'إنشاء حساب');
      expect(
        find.descendant(
          of: password,
          matching: find.textContaining('اختر كلمة مرور أطول'),
        ),
        findsOneWidget,
      );
      await tester.enterText(password, 'demo1234');
      await tapText(tester, 'إنشاء حساب');
      expect(
        find.descendant(
          of: username,
          matching: find.text('اسم المستخدم مستخدم.'),
        ),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'connection failure offers retry and blocks duplicate submission',
    (tester) async {
      final connection = Completer<void>();
      var requests = 0;
      final auth = MockAuth(
        connect: () {
          if (++requests == 1) return connection.future;
          return Future<void>.value();
        },
      );
      await tester.pumpWidget(testApp(null, auth));
      await tapText(tester, 'أنا طالب');
      await tester.enterText(find.byType(TextField).at(0), 'student');
      await tester.enterText(find.byType(TextField).at(1), 'demo1234');
      final submit = find.text('تسجيل الدخول');
      await tester.ensureVisible(submit);
      await tester.tap(submit);
      await tester.pump();
      final loading = find.widgetWithText(FilledButton, 'جارٍ التحقق…');
      expect(tester.widget<FilledButton>(loading).onPressed, isNull);
      expect(requests, 1);
      connection.completeError(const AuthConnectionException());
      await tester.pumpAndSettle();
      expect(find.text('تعذّر الاتصال. حاول مرة أخرى.'), findsOneWidget);
      await tapText(tester, 'إعادة المحاولة');
      expect(find.text('خلّها على ذوقك!'), findsOneWidget);
      expect(requests, 2);
    },
  );

  testWidgets('session expires in student home and sign-in restores it', (
    tester,
  ) async {
    final auth = MockAuth(
      now: tester.binding.clock.now,
      sessionDuration: const Duration(minutes: 1),
      connect: () async {},
    );
    await tester.pumpWidget(testApp(null, auth));
    await signInStudent(tester, 'student');
    await tapText(tester, 'التالي');
    await tapText(tester, 'تخطي');
    await tapText(tester, 'تخطي');
    expect(find.text('يلا يا student!'), findsOneWidget);
    await tester.pump(const Duration(minutes: 1));
    await tester.pumpAndSettle();
    expect(auth.session, isNull);
    expect(find.text('انتهت جلستك'), findsOneWidget);
    expect(find.text('يلا يا student!'), findsNothing);
    await tapText(tester, 'العودة إلى تسجيل الدخول');
    await tester.enterText(find.byType(TextField).at(0), 'student');
    await tester.enterText(find.byType(TextField).at(1), 'demo1234');
    await tapText(tester, 'تسجيل الدخول');
    expect(find.text('يلا يا student!'), findsOneWidget);
    await tapText(tester, 'تسجيل الخروج');
    expect(auth.session, isNull);
    expect(find.text('يلا يا student!'), findsNothing);
  });

  testWidgets('teacher route denies a session whose role changed', (
    tester,
  ) async {
    final auth = MockAuth(connect: () async {});
    await tester.pumpWidget(testApp(null, auth));
    await tapText(tester, 'أنا معلم');
    await tester.enterText(find.byType(TextField).at(0), 'teacher');
    await tester.enterText(find.byType(TextField).at(1), 'demo1234');
    await tapText(tester, 'تسجيل الدخول');
    expect(find.text('الفصول المتاحة'), findsOneWidget);

    await auth.authenticate(
      role: AccessRole.student,
      username: 'student',
      password: 'demo1234',
    );
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    expect(find.text('الفصول المتاحة'), findsNothing);
    expect(find.text('لا يمكنك الوصول إلى هذا الفصل'), findsOneWidget);
    expect(auth.session, isNull);
  });

  testWidgets('debug preview resizes the app and preserves sign-in state', (
    tester,
  ) async {
    await tester.pumpWidget(DevicePreview(app: testApp()));
    await tester.pumpAndSettle();

    MediaQueryData screen(String label) =>
        MediaQuery.of(tester.element(find.text(label)));

    expect(screen('يلّا نبدأ!').size, const Size(1024, 1366));
    expect(screen('يلّا نبدأ!').orientation, Orientation.portrait);
    await tapText(tester, 'أنا طالب');
    await tester.enterText(find.byType(TextField).first, 'demo learner');

    await tapText(tester, 'Landscape');
    expect(screen('تسجيل الدخول').size, const Size(1366, 1024));
    await tapText(tester, 'iPhone');
    expect(screen('تسجيل الدخول').size, const Size(844, 390));
    await tapText(tester, 'Portrait');
    expect(screen('تسجيل الدخول').size, const Size(390, 844));
    expect(
      tester.widget<TextField>(find.byType(TextField).first).controller!.text,
      'demo learner',
    );
  });

  testWidgets('welcome mascot exits before the sign-in entrance', (
    tester,
  ) async {
    Map<String, dynamic> avatar = {};
    await tester.pumpWidget(testApp((config) => avatar = config));
    await tester.pumpAndSettle();

    expect(avatar['scene'], 'welcome-peek');
    expect(find.text('تعال نكتشف الذكاء الاصطناعي سوا!'), findsOneWidget);
    expect(find.text('اختر كيف تبدأ رحلتك؟'), findsNothing);
    await showRoles(tester);
    expect(avatar['scene'], 'steady');
    expect(find.text('اختر كيف تبدأ رحلتك؟'), findsOneWidget);
    await back(tester);
    expect(find.text('يلّا نبدأ!'), findsOneWidget);
    expect(avatar['scene'], 'steady');
    await showRoles(tester);
    expect(find.textContaining('نسخة تجريبية'), findsNothing);
    final student = find.text('أنا طالب');
    await tester.ensureVisible(student);
    await tester.tap(student);
    await tester.pump();
    expect(avatar['scene'], 'exit');
    expect(find.byType(TextField), findsNothing);

    await tester.pumpAndSettle();
    expect(avatar['scene'], 'side');
    expect(find.byType(TextField), findsNWidgets(2));
    await back(tester);
    expect(avatar['scene'], 'steady');
  });

  testWidgets('reduced motion skips the exit delay and disables flight', (
    tester,
  ) async {
    tester.platformDispatcher.accessibilityFeaturesTestValue =
        const FakeAccessibilityFeatures(disableAnimations: true);
    addTearDown(tester.platformDispatcher.clearAccessibilityFeaturesTestValue);

    Map<String, dynamic> avatar = {};
    await tester.pumpWidget(testApp((config) => avatar = config));
    await tester.pumpAndSettle();
    expect(avatar['reducedMotion'], true);
    expect(avatar['fly'], false);
    expect(avatar['scene'], 'steady');

    await showRoles(tester);
    final teacher = find.text('أنا معلم');
    await tester.ensureVisible(teacher);
    await tester.tap(teacher);
    await tester.pump();
    expect(find.byType(TextField), findsNWidgets(2));
    expect(avatar['reducedMotion'], true);
  });

  testWidgets('returning student restores avatar and both answers', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(390, 844));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    Map<String, dynamic> avatar = {};
    await tester.pumpWidget(testApp((config) => avatar = config));
    await tester.pumpAndSettle();

    await showRoles(tester);
    final student = find.text('أنا طالب');
    expect(Directionality.of(tester.element(student)), TextDirection.rtl);
    expect(
      tester.getTopLeft(student).dy,
      greaterThan(tester.getBottomLeft(find.byKey(avatarKey)).dy),
    );
    expect(avatar['body'], '#ffffff');

    await signInStudent(tester, 'student');

    final lavender = find.byTooltip('لافندر');
    await tester.ensureVisible(lavender);
    await tester.tap(lavender);
    await tester.pumpAndSettle();
    await tapText(tester, 'نظارة');
    expect(avatar['body'], '#c4b2ed');
    expect(avatar['accessories'], ['glasses']);
    await tapText(tester, 'إعادة ضبط');
    expect(avatar['body'], '#ffffff');
    expect(avatar['accessories'], isEmpty);
    await tapText(tester, 'تاج');
    await tapText(tester, 'زهرة');
    await tapText(tester, 'هلال');
    await tapText(tester, 'قلب');
    expect(find.textContaining('يمكنك اختيار ٣ إكسسوارات فقط'), findsOneWidget);
    expect(avatar['accessories'], ['crown', 'flower', 'moon']);
    expect(tester.getRect(find.byKey(avatarKey)).top, greaterThanOrEqualTo(0));
    await tapText(tester, 'هلال');
    await tapText(tester, 'زهرة');
    await tapText(tester, 'الجسم من تحت');
    final mint = find.byTooltip('نعناعي');
    await tester.ensureVisible(mint);
    await tester.tap(mint);
    await tester.pumpAndSettle();
    expect(avatar['eye'], '#a6e1ce');
    await tapText(tester, 'البتلات');
    final navy = find.byTooltip('أزرق ليلي');
    await tester.ensureVisible(navy);
    await tester.tap(navy);
    await tester.pumpAndSettle();
    expect(avatar['visor'], '#233951');
    await tapText(tester, 'الجسم من فوق');
    await tester.ensureVisible(lavender);
    await tester.tap(lavender);
    await tester.pumpAndSettle();

    await tapText(tester, 'التالي');
    await tapText(tester, 'الروبوتات');
    await tapText(tester, 'التالي');
    await tapText(tester, 'أحب أجرب بنفسي');
    await tapText(tester, 'ابدأ رحلتي');

    expect(find.text('اهتماماتك: الروبوتات'), findsOneWidget);
    expect(find.text('نشاطك المفضل: أحب أجرب بنفسي'), findsOneWidget);
    expect(avatar['body'], '#c4b2ed');
    expect(avatar['accessories'], ['crown']);

    await tapText(tester, 'تسجيل الخروج');
    expect(avatar['body'], '#ffffff');
    expect(avatar['accessories'], isEmpty);
    expect(find.text('يلا يا student!'), findsNothing);

    await signInStudent(tester, 'student');
    expect(find.text('يلا يا student!'), findsOneWidget);
    expect(find.text('خلّها على ذوقك!'), findsNothing);
    expect(find.text('اهتماماتك: الروبوتات'), findsOneWidget);
    expect(find.text('نشاطك المفضل: أحب أجرب بنفسي'), findsOneWidget);
    expect(avatar['accessories'], ['crown']);
    expect(avatar['eye'], '#a6e1ce');
    expect(avatar['visor'], '#233951');

    await tapText(tester, 'تعديل رفيقي');
    await tapText(tester, 'نظارة');
    await tapText(tester, 'حفظ');
    expect(find.text('يلا يا student!'), findsOneWidget);
    expect(find.text('وش الأشياء اللي تحبها؟'), findsNothing);
    expect(find.text('اهتماماتك: الروبوتات'), findsOneWidget);
    expect(avatar['accessories'], ['crown', 'glasses']);

    await tapText(tester, 'تعديل رفيقي');
    await tapText(tester, 'إعادة ضبط');
    await back(tester);
    expect(find.text('يلا يا student!'), findsOneWidget);
    expect(avatar['accessories'], ['crown', 'glasses']);

    await tapText(tester, 'تسجيل الخروج');
    await signInStudent(tester, 'student');
    expect(avatar['accessories'], ['crown', 'glasses']);
  });

  testWidgets('tablet layout and mocked classroom registration', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(1024, 768));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(testApp());
    await tester.pumpAndSettle();

    await showRoles(tester);
    final student = find.text('أنا طالب');
    expect(
      tester.getTopLeft(find.byKey(avatarKey)).dx,
      greaterThan(tester.getTopRight(student).dx),
    );
    await tapText(tester, 'أنا طالب');
    await tapText(tester, 'طالب جديد؟');
    final fields = find.byType(TextField);
    await tester.enterText(fields.at(0), 'demo learner');
    await tester.enterText(fields.at(1), 'demo1234');
    await tester.enterText(fields.at(2), 'wrong');
    await tapText(tester, 'إنشاء حساب');
    expect(find.text('رمز الفصل غير صحيح.'), findsOneWidget);

    await tester.enterText(fields.at(2), 'lubna4');
    await tapText(tester, 'إنشاء حساب');
    await tapText(tester, 'التالي');
    await tapText(tester, 'تخطي');
    await tapText(tester, 'تخطي');
    expect(find.text('يلا يا demo learner!'), findsOneWidget);

    await tapText(tester, 'تسجيل الخروج');
    await signInStudent(tester, 'demo learner');
    expect(find.text('يلا يا demo learner!'), findsOneWidget);
    expect(find.text('تخطي'), findsNothing);

    await tapText(tester, 'تسجيل الخروج');
    await signInStudent(tester, 'student');
    expect(find.text('خلّها على ذوقك!'), findsOneWidget);
    expect(find.text('يلا يا demo learner!'), findsNothing);
  });

  testWidgets(
    'flower customization keeps the chosen look on the interest step',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(390, 844));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      var avatar = <String, dynamic>{};
      await tester.pumpWidget(
        LubnaApp(
          initialRole: AccessRole.student,
          auth: MockAuth(connect: () async {}),
          avatarBuilder: (config) {
            avatar = config;
            return const SizedBox.expand();
          },
        ),
      );
      await tester.pumpAndSettle();
      final fields = find.byType(TextField);
      await tester.enterText(fields.at(0), 'student');
      await tester.enterText(fields.at(1), MockAuth.demoPassword);
      await tapText(tester, 'تسجيل الدخول');
      expect(avatar['style'], 'flower');

      for (final (area, swatch) in [
        ('الذهبي', 'سماوي لامع'),
        ('الجسم من فوق', 'وردي'),
        ('الجسم من تحت', 'بنفسجي ناعم'),
        ('البتلات', 'تركواز'),
      ]) {
        await tapText(tester, area);
        final color = find.byTooltip(swatch);
        await tester.ensureVisible(color);
        await tester.tap(color);
        await tester.pumpAndSettle();
      }
      for (final item in ['نظارة', 'ربطة', 'زهرة', 'نجمة']) {
        await tapText(tester, item);
      }
      expect(
        find.textContaining('يمكنك اختيار ٣ إكسسوارات فقط'),
        findsOneWidget,
      );
      await tapText(tester, 'التالي');
      expect(find.text('وش تحب؟'), findsOneWidget);
      expect(avatar['style'], 'flower');
      expect(avatar['light'], '#80bafb');
      expect(avatar['body'], '#f3b7c8');
      expect(avatar['eye'], '#9775d1');
      expect(avatar['visor'], '#53bdb0');
      expect(avatar['accessories'], ['glasses', 'bowtie', 'flower']);
    },
  );

  testWidgets('back stays within onboarding or returns to clean sign-in', (
    tester,
  ) async {
    await tester.pumpWidget(testApp());
    await tester.pumpAndSettle();
    await tapText(tester, 'أنا طالب');
    await tapText(tester, 'طالب جديد؟');
    await back(tester);
    expect(find.widgetWithText(TextField, 'رمز الفصل'), findsNothing);
    expect(find.text('تسجيل الدخول'), findsOneWidget);
    await back(tester);

    await signInStudent(tester, 'student');
    await tapText(tester, 'التالي');
    await tapText(tester, 'الروبوتات');
    await tapText(tester, 'التالي');
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FilterChip>(find.widgetWithText(FilterChip, 'الروبوتات'))
          .selected,
      isTrue,
    );
    await back(tester);
    await back(tester);
    expect(find.text('تسجيل الدخول'), findsOneWidget);
    expect(
      tester.widget<TextField>(find.byType(TextField).at(1)).controller!.text,
      isEmpty,
    );
    await back(tester);
    await signInStudent(tester, 'student');
    expect(find.text('خلّها على ذوقك!'), findsOneWidget);
    expect(find.text('يلا يا student!'), findsNothing);
  });
}
