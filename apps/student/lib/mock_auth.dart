import 'auth.dart';
import 'student_profile.dart';

class MockAuth implements AuthGateway {
  MockAuth({
    DateTime Function()? now,
    this.sessionDuration = const Duration(minutes: 30),
    this.connect,
  }) : _now = now ?? DateTime.now;

  static const classroomCode = 'LUBNA4';
  static const demoPassword = 'demo1234';

  final DateTime Function() _now;
  final Duration sessionDuration;
  final Future<void> Function()? connect;
  bool _firstRequest = true;
  int _requestGeneration = 0;
  AuthSession? _session;
  final _profiles = <String, StudentProfile>{};

  final _accounts =
      <String, ({String password, AccessRole role, String classroom})>{
        'student': (
          password: demoPassword,
          role: AccessRole.student,
          classroom: classroomCode,
        ),
        'teacher': (
          password: demoPassword,
          role: AccessRole.teacher,
          classroom: classroomCode,
        ),
      };

  @override
  AuthSession? get session => _session;

  @override
  Duration? get timeUntilExpiry => _session?.expiresAt.difference(_now());

  Future<void> _waitForConnection() async {
    if (connect case final connect?) {
      await connect();
      return;
    }
    final shouldFail =
        _firstRequest &&
        const bool.fromEnvironment('T01_MOCK_FAIL_FIRST_REQUEST');
    _firstRequest = false;
    await Future<void>.delayed(const Duration(milliseconds: 350));
    if (shouldFail) throw const AuthConnectionException();
  }

  @override
  Future<AuthError?> authenticate({
    required AccessRole role,
    required String username,
    required String password,
    String? classroomCode,
  }) async {
    final generation = ++_requestGeneration;
    _session = null;
    final errors = validateAccessForm(
      username,
      password,
      classroomCode: classroomCode,
      mock: true,
    );
    if (errors.isNotEmpty) return errors.values.first;
    final name = username.trim();
    await _waitForConnection();
    if (generation != _requestGeneration) return AuthError.invalidCredentials;

    if (classroomCode != null) {
      if (role != AccessRole.student) return AuthError.invalidCredentials;
      if (classroomCode.trim().toUpperCase() != MockAuth.classroomCode) {
        return AuthError.invalidClassCode;
      }
      if (_accounts.containsKey(name)) return AuthError.duplicateUser;
      _accounts[name] = (
        password: password,
        role: role,
        classroom: MockAuth.classroomCode,
      );
    }

    final account = _accounts[name];
    if (account == null ||
        account.role != role ||
        account.password != password) {
      return AuthError.invalidCredentials;
    }
    _session = AuthSession(
      username: name,
      role: account.role,
      classroomCode: account.classroom,
      expiresAt: _now().add(sessionDuration),
    );
    return null;
  }

  @override
  AccessStatus authorize(AccessRole role, String classroomCode) {
    final session = _session;
    if (session == null) return AccessStatus.signedOut;
    if (!_now().isBefore(session.expiresAt)) return AccessStatus.expired;
    final account = _accounts[session.username];
    if (session.role != role || account?.role != role) {
      return AccessStatus.wrongRole;
    }
    if (session.classroomCode != classroomCode ||
        account?.classroom != classroomCode) {
      return AccessStatus.wrongClassroom;
    }
    return AccessStatus.allowed;
  }

  @override
  Future<AuthSession?> restore() async => _session;

  @override
  Future<StudentProfile> getProfile() async => StudentProfile.copy(
    _profiles.putIfAbsent(_session!.username, StudentProfile.new),
  );

  @override
  Future<StudentProfile> saveProfile(
    StudentProfile profile, {
    required bool onboarding,
  }) async {
    final username = _session!.username;
    final selected = profile.avatar.accessories;
    if (selected.length > AvatarPreferences.accessoryLimit) {
      throw const AuthApiException('ACCESSORY_LIMIT');
    }
    final saved = StudentProfile.copy(profile)..onboardingComplete = true;
    _profiles[username] = saved;
    return StudentProfile.copy(saved);
  }

  @override
  Future<List<TeacherClassroom>> getClassrooms() async => const [
    TeacherClassroom(classroomCode, 'الصف الرابع'),
  ];

  @override
  Future<AuthSession> switchClassroom(String classroomId) async => _session!;

  @override
  Future<void> signOut() async {
    _requestGeneration++;
    _session = null;
  }
}
