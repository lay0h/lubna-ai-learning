import 'auth.dart';
import 'mock_auth.dart';
import 'student_profile.dart';

enum AccessScreen {
  welcome,
  signIn,
  register,
  customize,
  interests,
  activity,
  studentHome,
  editAvatar,
  teacher,
  sessionExpired,
  accessDenied,
}

class AccessFlow {
  AccessFlow(this._auth, {this.localDemoPassword = false});

  final AuthGateway _auth;
  final bool localDemoPassword;
  StudentProfile? _profile;
  StudentProfile? _draft;
  AvatarPreferences _guestAvatar = AvatarPreferences();
  AccessScreen _screen = AccessScreen.welcome;
  AccessScreen get screen => _screen;
  AccessRole role = AccessRole.student;
  final errors = <AuthField, AuthError>{};
  bool loading = false;
  bool connectionError = false;
  String? actionError;
  String? _principal;
  bool _enterPending = false;

  bool get isMock => _auth is MockAuth;
  String get username => _auth.session?.username ?? '';
  String? get classroomId => _auth.session?.classroomCode;
  String? get classroomName => _auth.session?.classroomName;
  StudentProfile? get profile => _draft ?? _profile;
  AvatarPreferences get avatar => profile?.avatar ?? _guestAvatar;
  Duration? get timeUntilExpiry => _auth.timeUntilExpiry;
  List<TeacherClassroom> classrooms = const [];

  bool get canGoBack =>
      !loading &&
      screen != AccessScreen.welcome &&
      screen != AccessScreen.studentHome &&
      screen != AccessScreen.teacher;

  int? get onboardingStep => switch (screen) {
    AccessScreen.customize => 1,
    AccessScreen.interests => 2,
    AccessScreen.activity => 3,
    _ => null,
  };

  void chooseRole(AccessRole value) {
    _clearErrors();
    _enterPending = false;
    role = value;
    _screen = AccessScreen.signIn;
  }

  void toggleRegistration() {
    _screen = screen == AccessScreen.register
        ? AccessScreen.signIn
        : AccessScreen.register;
    _enterPending = false;
    _clearErrors();
  }

  void fieldChanged(AuthField field) {
    _enterPending = false;
    errors.remove(field);
    if (field == AuthField.username &&
        errors[AuthField.password] == AuthError.invalidCredentials) {
      errors.remove(AuthField.password);
    }
  }

  void _clearErrors() {
    errors.clear();
    connectionError = false;
    actionError = null;
  }

  void _reset() {
    _principal = null;
    _profile = null;
    _draft = null;
    classrooms = const [];
    _enterPending = false;
    _guestAvatar = AvatarPreferences();
    _screen = AccessScreen.welcome;
  }

  void _recordError(AuthApiException error) {
    errors.addAll(error.fields);
    switch (error.code) {
      case 'SESSION_EXPIRED':
      case 'INVALID_SESSION':
      case 'ACCESS_DENIED':
        _reset();
        _screen = error.code == 'SESSION_EXPIRED'
            ? AccessScreen.sessionExpired
            : AccessScreen.accessDenied;
      case 'RATE_LIMITED':
        actionError = 'محاولات كثيرة. انتظر قليلًا ثم أعد المحاولة.';
      case 'PROFILE_VERSION_MISMATCH':
      case 'ONBOARDING_ALREADY_COMPLETED':
        actionError = 'تغيّر ملفك. عد إلى الشاشة السابقة وحاول مرة أخرى.';
      case 'CLASSROOM_NOT_FOUND':
        actionError = 'لا يمكنك الوصول إلى هذا الفصل.';
      case 'ACCESSORY_LIMIT':
        actionError = 'يمكنك اختيار ٣ إكسسوارات فقط. أزل واحدًا لتختار غيره.';
      default:
        if (error.fields.isEmpty) {
          actionError = 'تعذّر إتمام الطلب. حاول مرة أخرى.';
        }
    }
  }

  Future<bool> _run(Future<void> Function() work) async {
    if (loading) return false;
    _clearErrors();
    loading = true;
    try {
      await work();
      return true;
    } on AuthConnectionException {
      connectionError = true;
      return false;
    } on AuthApiException catch (error) {
      _recordError(error);
      return false;
    } finally {
      loading = false;
    }
  }

  Future<bool> submit(String username, String password, String code) async {
    if (loading ||
        (screen != AccessScreen.register && screen != AccessScreen.signIn)) {
      return false;
    }
    final classroomCode = screen == AccessScreen.register ? code : null;
    if (!_enterPending) {
      _clearErrors();
      errors.addAll(
        validateAccessForm(
          username,
          password,
          classroomCode: classroomCode,
          mock: isMock,
          localDemo: localDemoPassword,
        ),
      );
      if (errors.isNotEmpty) return false;
    }
    final ok = await _run(() async {
      if (!_enterPending) {
        final error = await _auth.authenticate(
          role: role,
          username: username,
          password: password,
          classroomCode: classroomCode,
        );
        if (error != null) {
          final field = switch (error) {
            AuthError.duplicateUser ||
            AuthError.requiredUsername ||
            AuthError.invalidUsername => AuthField.username,
            AuthError.requiredClassroomCode ||
            AuthError.invalidClassCode => AuthField.classroomCode,
            _ => AuthField.password,
          };
          errors[field] = error;
          return;
        }
        _enterPending = true;
      }
      await _enter(_auth.session!);
    });
    return ok && errors.isEmpty;
  }

  Future<void> _enter(AuthSession session) async {
    role = session.role;
    if (session.role == AccessRole.teacher) {
      classrooms = await _auth.getClassrooms();
      _profile = null;
      _draft = null;
      _screen = AccessScreen.teacher;
    } else {
      _profile = await _auth.getProfile();
      _draft = _profile!.onboardingComplete
          ? null
          : StudentProfile.copy(_profile!);
      _screen = _profile!.onboardingComplete
          ? AccessScreen.studentHome
          : AccessScreen.customize;
    }
    _principal = session.accountId ?? session.username;
    _enterPending = false;
  }

  Future<void> refresh() async {
    await _run(() async {
      final session = await _auth.restore();
      if (session == null) {
        if (_principal != null) throw const AuthApiException('INVALID_SESSION');
        return;
      }
      if (isMock &&
          _auth.authorize(session.role, session.classroomCode) ==
              AccessStatus.expired) {
        await _auth.signOut();
        throw const AuthApiException('SESSION_EXPIRED');
      }
      final account = session.accountId ?? session.username;
      if (_principal != null && _principal != account) {
        if (isMock) await _auth.signOut();
        throw const AuthApiException('INVALID_SESSION');
      }
      if (_principal == null) {
        await _enter(session);
      }
    });
  }

  Future<bool> switchClassroom(String id) => _run(() async {
    await _auth.switchClassroom(id);
  });

  void beginAvatarEdit() {
    _draft = StudentProfile.copy(profile!);
    _screen = AccessScreen.editAvatar;
  }

  void resetAvatar() =>
      _draft!.avatar = AvatarPreferences()..fly = _draft!.avatar.fly;

  Future<void> finishAvatar() async {
    if (screen == AccessScreen.editAvatar) {
      await _saveProfile(onboarding: false);
    } else {
      _screen = AccessScreen.interests;
    }
  }

  void toggleInterest(String value) {
    if (!_draft!.interests.add(value)) _draft!.interests.remove(value);
  }

  void finishInterests({bool skip = false}) {
    if (skip) _draft!.interests.clear();
    _screen = AccessScreen.activity;
  }

  Future<void> completeInterests({bool skip = false}) async {
    if (loading || screen != AccessScreen.interests) return;
    if (skip) _draft!.interests.clear();
    await _saveProfile(onboarding: true);
  }

  void selectActivity(String value) => _draft!.preferredActivity = value;

  Future<void> finishOnboarding({bool skip = false}) async {
    if (skip) _draft!.preferredActivity = null;
    await _saveProfile(onboarding: true);
  }

  Future<void> _saveProfile({required bool onboarding}) async {
    await _run(() async {
      try {
        _profile = await _auth.saveProfile(_draft!, onboarding: onboarding);
      } on AuthApiException catch (error) {
        if (error.code != 'PROFILE_VERSION_MISMATCH' &&
            error.code != 'ONBOARDING_ALREADY_COMPLETED') {
          rethrow;
        }
        _profile = await _auth.getProfile();
        _draft = null;
        _screen = _profile!.onboardingComplete
            ? AccessScreen.studentHome
            : AccessScreen.customize;
        if (_screen == AccessScreen.customize) {
          _draft = StudentProfile.copy(_profile!);
        }
        actionError = 'تغيّر ملفك. عُرضت أحدث البيانات.';
        return;
      }
      _draft = null;
      _screen = AccessScreen.studentHome;
    });
  }

  Future<void> back() async {
    _clearErrors();
    switch (screen) {
      case AccessScreen.register:
        toggleRegistration();
      case AccessScreen.signIn:
        if (_auth.session != null) {
          await signOut();
        } else {
          _reset();
        }
      case AccessScreen.customize:
        if (await signOut()) _screen = AccessScreen.signIn;
      case AccessScreen.interests:
        _screen = AccessScreen.customize;
      case AccessScreen.activity:
        _screen = AccessScreen.interests;
      case AccessScreen.editAvatar:
        _draft = null;
        _screen = AccessScreen.studentHome;
      case AccessScreen.sessionExpired:
      case AccessScreen.accessDenied:
        _reset();
      case AccessScreen.welcome:
      case AccessScreen.studentHome:
      case AccessScreen.teacher:
        break;
    }
  }

  Future<bool> signOut() => _run(() async {
    await _auth.signOut();
    _reset();
  });
}
