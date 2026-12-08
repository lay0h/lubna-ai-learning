import 'dart:convert';
import 'dart:io';
import 'dart:ui' show Size;

// ignore: deprecated_member_use
import 'package:flutter/material.dart' show SizedBox, TextField, Widget;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';
import 'package:lubna_entry/api_auth.dart';
import 'package:lubna_entry/main.dart';

// The integration harness runs FastAPI on loopback. Only this test transport
// rewrites the HTTPS API origin, so the app's native TLS policy stays intact.
class _LoopbackTransport extends http.BaseClient {
  _LoopbackTransport(this.client, this.origin);

  final IOClient client;
  final Uri origin;
  final statuses = <int>[];

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final forwarded =
        http.Request(
            request.method,
            origin.replace(path: request.url.path, query: request.url.query),
          )
          ..followRedirects = false
          ..persistentConnection = false
          ..headers.addAll(request.headers)
          ..bodyBytes = await request.finalize().toBytes();
    final response = await client.send(forwarded);
    final bytes = await response.stream.toBytes();
    statuses.add(response.statusCode);
    return http.StreamedResponse(
      Stream.value(bytes),
      response.statusCode,
      headers: response.headers,
    );
  }
}

void main() {
  final fixturePath = Platform.environment['LUBNA_E2E_FIXTURE'];
  final fixtureJson = Platform.environment['LUBNA_E2E_FIXTURE_JSON'];
  final enabled = fixturePath != null || fixtureJson != null;
  final wire = enabled ? IOClient(HttpClient()) : null;
  if (wire != null) tearDownAll(wire.close);

  testWidgets('student and teacher complete live T01 journeys', (tester) async {
    final fixture =
        jsonDecode(fixtureJson ?? File(fixturePath!).readAsStringSync()) as Map;
    final origin = Uri.parse(fixture['origin'] as String);
    expect(origin.host, '127.0.0.1');
    expect(fixture['school'] as String, startsWith('synthetic-'));
    FlutterSecureStorage.setMockInitialValues({});
    final transport = _LoopbackTransport(wire!, origin);
    ApiAuth gateway() => ApiAuth(
      client: transport,
      apiBase: 'https://synthetic-api.invalid',
      school: fixture['school'] as String,
      browser: false,
    );
    var avatar = <String, dynamic>{};
    Widget app(ApiAuth auth) => LubnaApp(
      auth: auth,
      avatarBuilder: (config) {
        avatar = config;
        return const SizedBox.expand();
      },
    );

    Future<void> awaitText(String label) async {
      for (var attempt = 0; attempt < 80; attempt++) {
        await tester.pump(const Duration(milliseconds: 16));
        if (find.text(label).evaluate().isNotEmpty) return;
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 180)),
        );
      }
      fail(
        'Expected "$label". HTTP statuses: ${transport.statuses}',
      );
    }

    Future<void> tap(String label, {String? next}) async {
      await awaitText(label);
      final target = find.text(label).first;
      await tester.ensureVisible(target);
      await tester.pump(const Duration(milliseconds: 100));
      await tester.runAsync(() => tester.tap(target));
      if (next != null) {
        await awaitText(next);
      } else {
        await tester.pump(const Duration(milliseconds: 100));
      }
    }

    Future<void> enter(String label, String value) async {
      final field = find.byWidgetPredicate(
        (widget) =>
            widget is TextField && widget.decoration?.labelText == label,
      );
      await tester.ensureVisible(field);
      await tester.enterText(field, value);
      await tester.pump(const Duration(milliseconds: 16));
    }

    Future<void> swatch(String label) async {
      final target = find.byTooltip(label);
      await tester.ensureVisible(target);
      await tester.tap(target);
      await tester.pump(const Duration(milliseconds: 100));
    }

    void expectColors() {
      expect(avatar['body'], '#c4b2ed');
      expect(avatar['light'], '#ffc9a0');
      expect(avatar['eye'], '#a6e1ce');
      expect(avatar['visor'], '#233951');
    }

    await tester.binding.setSurfaceSize(const Size(1100, 850));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    var auth = gateway();
    await tester.pumpWidget(app(auth));
    await tap('يلّا نبدأ!', next: 'اختر كيف تبدأ رحلتك؟');
    await tap('أنا طالب', next: 'تسجيل الدخول');
    await tap('طالب جديد؟', next: 'إنشاء حساب');
    await enter('اسم المستخدم', fixture['student'] as String);
    await enter('كلمة المرور', fixture['studentPassword'] as String);
    await enter('رمز الفصل', fixture['code'] as String);
    await tap('إنشاء حساب', next: 'خلّها على ذوقك!');
    await swatch('لافندر');
    await tap('الذهبي');
    await swatch('خوخي');
    await tap('الجسم من تحت');
    await swatch('نعناعي');
    await tap('البتلات');
    await swatch('أزرق ليلي');
    await tap('تاج');
    await tap('زهرة');
    await tap('هلال');
    await tap('قلب');
    expect(find.textContaining('يمكنك اختيار ٣ إكسسوارات فقط'), findsOneWidget);
    await tap('التالي', next: 'وش الأشياء اللي تحبها؟');
    await tap('تخطي', next: 'وش تحب تسوي في التعلّم؟');
    await tap('تخطي', next: 'رحلتي');
    await tester.tap(find.byTooltip('ملفي'));
    await awaitText('تعديل رفيقي');
    expectColors();
    expect(avatar['accessories'], unorderedEquals(['crown', 'flower', 'moon']));

    // Recreate the Flutter app so the token must be restored from storage
    // and the profile fetched again from the server.
    await tester.pumpWidget(const SizedBox());
    auth = gateway();
    await tester.runAsync(() => tester.pumpWidget(app(auth)));
    await awaitText('رحلتي');
    await tester.tap(find.byTooltip('ملفي'));
    await awaitText('تعديل رفيقي');
    expectColors();
    expect(avatar['accessories'], unorderedEquals(['crown', 'flower', 'moon']));
    await tap('تعديل رفيقي', next: 'حفظ');
    await tap('تاج');
    await tap('نظارة');
    await tap('حفظ', next: 'تعديل رفيقي');
    await tap('تسجيل الخروج', next: 'يلّا نبدأ!');
    await tester.pumpWidget(const SizedBox());
    auth = gateway();
    await tester.runAsync(() => tester.pumpWidget(app(auth)));
    await tap('يلّا نبدأ!', next: 'اختر كيف تبدأ رحلتك؟');
    await tap('أنا طالب', next: 'تسجيل الدخول');
    await enter('اسم المستخدم', fixture['student'] as String);
    await enter('كلمة المرور', fixture['studentPassword'] as String);
    await tap('تسجيل الدخول', next: 'رحلتي');
    await tester.tap(find.byTooltip('ملفي'));
    await awaitText('تعديل رفيقي');
    expectColors();
    expect(
      avatar['accessories'],
      unorderedEquals(['flower', 'glasses', 'moon']),
    );
    await tap('تسجيل الخروج', next: 'أنا معلم');
    await tap('أنا معلم', next: 'تسجيل الدخول');
    await enter('اسم المستخدم', 'teacher');
    await enter('كلمة المرور', fixture['teacherPassword'] as String);
    await tap('تسجيل الدخول', next: 'بدأوا الرحلة');
    final before = auth.session!.classroomCode;
    final room = auth.session!.classroomName == 'Synthetic classroom A'
        ? 'Synthetic classroom B'
        : 'Synthetic classroom A';
    await tap(room);
    for (
      var attempt = 0;
      auth.session!.classroomCode == before && attempt < 80;
      attempt++
    ) {
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 180)),
      );
      await tester.pump(const Duration(milliseconds: 16));
    }
    expect(auth.session!.classroomCode, isNot(before));
    await awaitText('بدأوا الرحلة');
    await tap('تسجيل الخروج', next: 'أنا طالب');
    expect(auth.session, isNull);
    await tester.pumpWidget(const SizedBox());
  }, skip: !enabled);
}
