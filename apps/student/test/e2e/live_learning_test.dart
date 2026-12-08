import 'dart:convert';
import 'dart:io';
import 'dart:ui' show Size;

// ignore: deprecated_member_use
import 'package:flutter/material.dart' show SizedBox, Slider;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';
import 'package:lubna_entry/api_auth.dart';
import 'package:lubna_entry/auth.dart';
import 'package:lubna_entry/main.dart';

class _Loopback extends http.BaseClient {
  _Loopback(this.origin, this.client);
  final Uri origin;
  final IOClient client;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final copy = http.Request(
      request.method,
      origin.replace(path: request.url.path, query: request.url.query),
    )..headers.addAll(request.headers);
    copy.bodyBytes = await request.finalize().toBytes();
    final response = await client.send(copy);
    final bytes = await response.stream.toBytes();
    return http.StreamedResponse(
      Stream.value(bytes),
      response.statusCode,
      headers: response.headers,
    );
  }

  @override
  void close() => client.close();
}

void main() {
  final path = Platform.environment['LUBNA_T03_E2E_FIXTURE'];
  final wire = path == null ? null : IOClient(HttpClient());
  if (wire != null) tearDownAll(wire.close);
  testWidgets('T03 saves both Flutter activities through FastAPI', (
    tester,
  ) async {
    final fixture = jsonDecode(File(path!).readAsStringSync()) as Map;
    final origin = Uri.parse(fixture['origin'] as String);
    expect(origin.host, '127.0.0.1');
    expect(fixture['school'], startsWith('synthetic-'));
    final client = _Loopback(origin, wire!);
    FlutterSecureStorage.setMockInitialValues({});
    final auth = ApiAuth(
      client: client,
      apiBase: 'https://synthetic.invalid',
      school: fixture['school'] as String,
      browser: false,
    );
    await tester.runAsync(() async {
      expect(
        await auth.authenticate(
          role: AccessRole.student,
          username: 'student',
          password: fixture['studentPassword'] as String,
        ),
        isNull,
      );
      final profile = await auth.getProfile();
      if (!profile.onboardingComplete) {
        await auth.saveProfile(profile, onboarding: true);
      }
    });

    Future<void> visible(String label) async {
      for (var i = 0; i < 75; i++) {
        await tester.pump(const Duration(milliseconds: 45));
        if (find.text(label).evaluate().isNotEmpty) return;
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 150)),
        );
      }
      fail('Missing T03 UI label: $label');
    }

    Future<void> tap(String label, {String? next}) async {
      await visible(label);
      final target = find.text(label).first;
      await tester.ensureVisible(target);
      await tester.runAsync(() => tester.tap(target));
      await tester.pump(const Duration(milliseconds: 180));
      if (next != null) await visible(next);
    }

    await tester.binding.setSurfaceSize(const Size(1024, 1366));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.runAsync(
      () => tester.pumpWidget(
        LubnaApp(auth: auth, avatarBuilder: (_) => const SizedBox.expand()),
      ),
    );
    await tap('عالم الاكتشاف', next: 'ابدأ النشاط');
    await tap('ابدأ النشاط', next: 'ابدأ التجربة');
    await tap('ابدأ التجربة', next: 'مساعد صوتي في الجوال يفهم سؤالك ويجيبك');
    final answers = [
      ('يستخدم الذكاء الاصطناعي', 'مصباح يضيء عندما تضغط المفتاح'),
      ('لا يستخدم الذكاء الاصطناعي', 'تطبيق فيديو يقترح عليك مقاطع قد تعجبك'),
      ('يستخدم الذكاء الاصطناعي', 'آلة حاسبة تجمع 7 + 5'),
      (
        'لا يستخدم الذكاء الاصطناعي',
        'تطبيق يترجم لوحة مكتوبة بلغة أخرى عندما تصوّرها',
      ),
      ('يستخدم الذكاء الاصطناعي', 'ساعة منبّه ترنّ في السادسة صباحًا'),
      (
        'لا يستخدم الذكاء الاصطناعي',
        'بريد إلكتروني يضع الرسائل المزعجة في مجلد خاص',
      ),
      ('يستخدم الذكاء الاصطناعي', 'باب يُفتح بمفتاح معدني'),
      ('لا يستخدم الذكاء الاصطناعي', 'اكتمل النشاط وتحقّق معيار الإتقان.'),
    ];
    for (final (answer, next) in answers) {
      await tap(answer, next: next);
    }
    await tap('العودة إلى الخريطة', next: 'راجع النشاط');
    await tester.tap(find.byTooltip('رجوع إلى الرحلة'));
    await visible('عالم الرؤية');
    await tap('عالم الرؤية', next: 'ابدأ النشاط');
    await tap('ابدأ النشاط', next: 'ابدأ التجربة');
    await tap('ابدأ التجربة', next: 'تحقّق من اللون');

    for (final (name, channels, feedback) in [
      ('أصفر', [255, 255, 0], 'أحسنت! أحمر + أخضر = أصفر.'),
      ('سماوي', [0, 255, 255], 'رائع! أخضر + أزرق = سماوي.'),
      ('أبيض', [255, 255, 255], 'ممتاز! كل الأضواء بأقوى قوة = أبيض.'),
    ]) {
      await tap(name);
      final sliders = find.byType(Slider);
      for (final (index, value) in channels.indexed) {
        tester.widget<Slider>(sliders.at(index)).onChanged!(value.toDouble());
      }
      await tester.pump();
      await tap('تحقّق من اللون', next: feedback);
    }
    await visible('اكتمل النشاط التدريبي.');
    await tester.runAsync(() async {
      for (final key in ['ai-around-me', 'how-ai-sees']) {
        final saved = await auth.learningRequest('POST', 'lessons/$key/start');
        expect(saved['activityCompleted'], isTrue);
        expect(saved['completed'], key != 'how-ai-sees');
        expect(saved['correct'], hasLength(key == 'ai-around-me' ? 8 : 3));
      }
    });
    await tester.pumpWidget(const SizedBox());
  }, skip: path == null);
}
