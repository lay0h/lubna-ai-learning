import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:lubna_entry/api_auth.dart';
import 'package:lubna_entry/auth.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test(
    'CV reports unavailable data while T01 keeps generic server errors',
    () async {
      final gateway = ApiAuth(
        apiBase: 'https://api.example.test',
        school: 'synthetic-preview',
        browser: false,
        client: MockClient(
          (request) async => http.Response(
            jsonEncode({'code': 'CV_STORAGE_NOT_CONFIGURED'}),
            503,
          ),
        ),
      );
      await expectLater(
        gateway.cvRequest('GET', 'status'),
        throwsA(
          isA<AuthApiException>().having(
            (error) => error.code,
            'code',
            'CV_STORAGE_NOT_CONFIGURED',
          ),
        ),
      );
      await expectLater(
        gateway.authenticate(
          role: AccessRole.student,
          username: 'student',
          password: 'synthetic',
        ),
        throwsA(isA<AuthConnectionException>()),
      );
    },
  );

  test(
    'native client restores secure token and clears it after revocation',
    () async {
      FlutterSecureStorage.setMockInitialValues({});
      const fakeToken = 'synthetic-test-token';
      final requests = <String>[];
      final client = MockClient((request) async {
        requests.add('${request.method} ${request.url.path}');
        expect(request.url.origin, 'https://api.example.test');
        if (request.method == 'POST') {
          expect(request.headers['authorization'], isNull);
          return http.Response(
            jsonEncode({
              'account_id': 'student-id',
              'display_name': 'متعلم',
              'role': 'student',
              'classroom': {'id': 'room-id', 'display_name': 'الصف الرابع'},
              'expires_at': '2030-01-01T10:00:00Z',
              'session_token': fakeToken,
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        expect(request.headers['authorization'], 'Bearer $fakeToken');
        if (request.method == 'DELETE') return http.Response('', 204);
        return http.Response(
          jsonEncode({
            'account_id': 'student-id',
            'display_name': 'متعلم',
            'role': 'student',
            'classroom': {'id': 'room-id', 'display_name': 'الصف الرابع'},
            'expires_at': '2030-01-01T10:00:00Z',
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      });
      ApiAuth gateway() => ApiAuth(
        apiBase: 'https://api.example.test',
        school: 'synthetic',
        browser: false,
        client: client,
      );
      await gateway().authenticate(
        role: AccessRole.student,
        username: 'student',
        password: 'synthetic password',
      );
      final second = gateway();
      expect((await second.restore())?.accountId, 'student-id');
      await second.signOut();
      expect(await gateway().restore(), isNull);
      expect(requests, [
        'POST /v1/schools/synthetic/auth/session',
        'GET /v1/schools/synthetic/auth/session',
        'DELETE /v1/schools/synthetic/auth/session',
      ]);
    },
  );
}
