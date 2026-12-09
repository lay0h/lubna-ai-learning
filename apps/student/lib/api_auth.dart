import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'auth.dart';
import 'student_profile.dart';

const _interestKeys = {
  'الرسم والتصميم': 'art_design',
  'العلوم والتجارب': 'science',
  'الحيوانات والطبيعة': 'nature',
  'الفضاء': 'space',
  'الروبوتات': 'robotics',
  'القصص': 'stories',
  'الرياضة': 'sports',
  'الألغاز': 'puzzles',
};
const _activityKeys = {
  'أحب أجرب بنفسي': 'hands_on',
  'أحب أشوف الصور': 'pictures',
  'أحب أسمع القصص': 'stories',
  'أحب أحل التحديات': 'challenges',
};

class ApiAuth implements AuthGateway {
  ApiAuth({
    http.Client? client,
    FlutterSecureStorage? storage,
    this.apiBase = const String.fromEnvironment('T01_API_BASE_URL'),
    this.school = const String.fromEnvironment('T01_SCHOOL_SLUG'),
    this.browser = kIsWeb,
  }) : _client = client ?? http.Client(),
       _storage =
           storage ??
           const FlutterSecureStorage(
             iOptions: IOSOptions(
               accessibility: KeychainAccessibility.unlocked_this_device,
             ),
           );

  final http.Client _client;
  final FlutterSecureStorage _storage;
  final String apiBase;
  final String school;
  final bool browser;

  String? _token;
  AuthSession? _session;
  @override
  AuthSession? get session => _session;
  @override
  Duration? get timeUntilExpiry =>
      _session?.expiresAt.difference(DateTime.now());

  Uri _base() {
    final uri = Uri.tryParse(
      browser && apiBase.isEmpty ? Uri.base.origin : apiBase,
    );
    final loopback =
        uri != null &&
        const ['127.0.0.1', 'localhost', '::1', '10.0.2.2'].contains(uri.host);
    if (uri == null ||
        !uri.hasAuthority ||
        uri.userInfo.isNotEmpty ||
        uri.hasQuery ||
        uri.hasFragment ||
        (uri.scheme != 'https' &&
            !(loopback && uri.scheme == 'http' && browser)) ||
        (browser && uri.origin != Uri.base.origin) ||
        !RegExp(r'^[a-z0-9]+(-[a-z0-9]+)*$').hasMatch(school) ||
        school.length > 63) {
      throw const AuthConnectionException();
    }
    return uri;
  }

  String get _storageKey => 'lubna.t01.${_base().toString()}.$school';

  Future<Map<String, dynamic>> learningRequest(
    String method,
    String path, {
    Map<String, dynamic>? body,
  }) => _request(method, 'learning/$path', body: body);

  Future<Map<String, dynamic>> teacherRequest(
    String method,
    String path, {
    Map<String, dynamic>? body,
  }) => _request(method, 'teacher/$path', body: body);

  Future<Map<String, dynamic>> cvRequest(
    String method,
    String path, {
    Map<String, dynamic>? body,
  }) => _request(
    method,
    'cv/$path',
    body: body,
    serviceErrors: const {
      'CV_STORAGE_NOT_CONFIGURED',
      'CV_DATASET_UNAVAILABLE',
      'CV_SERVICE_UNAVAILABLE',
    },
  );

  Future<T> _onDevice<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on PlatformException {
      throw const AuthConnectionException();
    } on MissingPluginException {
      throw const AuthConnectionException();
    }
  }

  Future<Map<String, dynamic>> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    int? version,
    Set<String> serviceErrors = const {},
  }) async {
    final base = _base();
    final uri = base.replace(
      pathSegments: [
        ...base.pathSegments.where((part) => part.isNotEmpty),
        'v1',
        'schools',
        school,
        ...path.split('/'),
      ],
    );
    final request = http.Request(method, uri)
      ..followRedirects = false
      ..headers.addAll({
        'Accept': 'application/json',
        if (browser) 'X-Lubna-Session': 'cookie',
        if (!browser && _token != null) 'Authorization': 'Bearer $_token',
        if (version != null) 'If-Match': '"profile-$version"',
      });
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    final timeout = switch ((path, school)) {
      ('learning/tutor/v1/question', 'synthetic-team-testing')
          when const ['127.0.0.1', 'localhost', '::1'].contains(base.host) =>
        const Duration(seconds: 385),
      ('learning/tutor/v1/question', 'synthetic-render') => const Duration(
        seconds: 145,
      ),
      _ => const Duration(seconds: 15),
    };
    try {
      final response = await _client
          .send(request)
          .then(http.Response.fromStream)
          .timeout(timeout);
      if (response.statusCode == 204) return {};
      if (response.statusCode >= 500 && serviceErrors.isEmpty) {
        throw const AuthConnectionException();
      }
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is! Map<String, dynamic>) {
        throw const AuthConnectionException();
      }
      if (response.statusCode >= 500 &&
          !serviceErrors.contains(decoded['code'])) {
        throw const AuthConnectionException();
      }
      if (response.statusCode >= 200 && response.statusCode < 300) {
        return decoded;
      }

      final fields = <AuthField, AuthError>{};
      for (final item in decoded['errors'] as List? ?? const []) {
        if (item is! Map<String, dynamic>) continue;
        final field = switch (item['field']) {
          'username' => AuthField.username,
          'password' => AuthField.password,
          'classroom_code' => AuthField.classroomCode,
          _ => null,
        };
        if (field != null) {
          fields[field] = switch (item['code']) {
            'REQUIRED_USERNAME' => AuthError.requiredUsername,
            'REQUIRED_PASSWORD' => AuthError.requiredPassword,
            'REQUIRED_CLASSROOM_CODE' => AuthError.requiredClassroomCode,
            'INVALID_USERNAME' => AuthError.invalidUsername,
            'WEAK_PASSWORD' => AuthError.weakPassword,
            'INVALID_CLASSROOM_CODE' => AuthError.invalidClassCode,
            'DUPLICATE_USERNAME' => AuthError.duplicateUser,
            'INVALID_CREDENTIALS' => AuthError.invalidCredentials,
            _ => AuthError.invalidField,
          };
        }
      }
      throw AuthApiException(
        decoded['code'] as String? ?? 'CONNECTION_ERROR',
        fields: fields,
      );
    } on http.ClientException {
      throw const AuthConnectionException();
    } on TimeoutException {
      throw const AuthConnectionException();
    } on FormatException {
      throw const AuthConnectionException();
    } on TypeError {
      throw const AuthConnectionException();
    }
  }

  AuthSession _readSession(Map<String, dynamic> json) {
    final classroom = json['classroom'] as Map<String, dynamic>;
    return AuthSession(
      username: json['display_name'] as String,
      accountId: json['account_id'] as String,
      role: AccessRole.values.byName(json['role'] as String),
      classroomCode: classroom['id'] as String,
      classroomName: classroom['display_name'] as String,
      expiresAt: DateTime.parse(json['expires_at'] as String),
    );
  }

  Future<AuthSession> _accept(Map<String, dynamic> json) async {
    final result = _readSession(json);
    if (!browser) {
      final token = json['session_token'] as String;
      await _onDevice(() => _storage.write(key: _storageKey, value: token));
      _token = token;
    }
    return _session = result;
  }

  Future<void> _clear() async {
    _session = null;
    _token = null;
    if (!browser) await _onDevice(() => _storage.delete(key: _storageKey));
  }

  @override
  Future<AuthError?> authenticate({
    required AccessRole role,
    required String username,
    required String password,
    String? classroomCode,
  }) async {
    await _accept(
      await _request(
        'POST',
        classroomCode == null ? 'auth/session' : 'auth/student/register',
        body: {
          'username': username.trim(),
          'password': password,
          if (classroomCode == null)
            'role': role.name
          else
            'classroom_code': classroomCode,
        },
      ),
    );
    return null;
  }

  @override
  Future<AuthSession?> restore() async {
    if (!browser) {
      _token ??= await _onDevice(() => _storage.read(key: _storageKey));
      if (_token == null) return null;
    }
    try {
      return _session = _readSession(await _request('GET', 'auth/session'));
    } on AuthApiException catch (error) {
      if (error.code == 'INVALID_SESSION' || error.code == 'SESSION_EXPIRED') {
        final hadSession = _session != null;
        final expired =
            error.code == 'SESSION_EXPIRED' ||
            (timeUntilExpiry?.isNegative ?? false);
        await _clear();
        if (expired) throw const AuthApiException('SESSION_EXPIRED');
        if (hadSession) rethrow;
        return null;
      }
      rethrow;
    }
  }

  @override
  AccessStatus authorize(AccessRole role, String classroomCode) {
    final current = _session;
    if (current == null) return AccessStatus.signedOut;
    if (current.role != role) return AccessStatus.wrongRole;
    if (current.classroomCode != classroomCode) {
      return AccessStatus.wrongClassroom;
    }
    return AccessStatus.allowed;
  }

  StudentProfile _profile(Map<String, dynamic> json) {
    final avatar = json['avatar'] as Map<String, dynamic>;
    final interests = (json['interests'] as List).toSet();
    return StudentProfile()
      ..version = json['version'] as int
      ..onboardingComplete = json['onboarding_completed_at'] != null
      ..preferredActivity = _activityKeys.entries
          .where((entry) => entry.value == json['preferred_activity'])
          .firstOrNull
          ?.key
      ..interests.addAll(
        _interestKeys.entries
            .where((entry) => interests.contains(entry.value))
            .map((entry) => entry.key),
      )
      ..avatar.accessories.addAll(
        (avatar['accessories'] as List).cast<String>(),
      )
      ..avatar.fly = avatar['fly'] as bool
      ..avatar.setColor(AvatarColor.body, avatar['body'] as String)
      ..avatar.setColor(AvatarColor.light, avatar['light'] as String)
      ..avatar.setColor(AvatarColor.glow, avatar['eye'] as String)
      ..avatar.setColor(
        AvatarColor.visor,
        avatar['visor'] as String? ?? AvatarPreferences.defaultVisor,
      );
  }

  @override
  Future<StudentProfile> getProfile() async =>
      _profile(await _request('GET', 'me/student-profile'));

  @override
  Future<StudentProfile> saveProfile(
    StudentProfile profile, {
    required bool onboarding,
  }) async {
    final avatar = profile.avatar.toConfig();
    return _profile(
      await _request(
        'PUT',
        'me/student-profile/${onboarding ? 'onboarding' : 'avatar'}',
        version: profile.version,
        body: onboarding
            ? {
                'avatar': avatar,
                'interests': [
                  for (final interest in profile.interests)
                    _interestKeys[interest]!,
                ],
                'preferred_activity': _activityKeys[profile.preferredActivity],
              }
            : avatar,
      ),
    );
  }

  @override
  Future<List<TeacherClassroom>> getClassrooms() async {
    final json = await _request('GET', 'me/classrooms');
    return [
      for (final room in json['items'] as List)
        TeacherClassroom(room['id'] as String, room['display_name'] as String),
    ];
  }

  @override
  Future<AuthSession> switchClassroom(String classroomId) async => _accept(
    await _request(
      'POST',
      'auth/session/classroom',
      body: {'classroom_id': classroomId},
    ),
  );

  @override
  Future<void> signOut() async {
    await _request('DELETE', 'auth/session');
    await _clear();
  }

  void close() => _client.close();
}
