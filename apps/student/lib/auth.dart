import 'student_profile.dart';

enum AccessRole { student, teacher }

enum AuthField { username, password, classroomCode }

enum AuthError {
  requiredUsername,
  requiredPassword,
  requiredClassroomCode,
  weakPassword,
  invalidClassCode,
  duplicateUser,
  invalidCredentials,
  invalidUsername,
  invalidField,
}

enum AccessStatus { allowed, signedOut, expired, wrongRole, wrongClassroom }

class AuthSession {
  const AuthSession({
    required this.username,
    required this.role,
    required this.classroomCode,
    required this.expiresAt,
    this.classroomName,
    this.accountId,
  });

  final String username;
  final AccessRole role;
  final String classroomCode;
  final String? classroomName;
  final String? accountId;
  final DateTime expiresAt;
}

class AuthConnectionException implements Exception {
  const AuthConnectionException();
}

class AuthApiException implements Exception {
  const AuthApiException(this.code, {this.fields = const {}});

  final String code;
  final Map<AuthField, AuthError> fields;
}

class TeacherClassroom {
  const TeacherClassroom(this.id, this.name);

  final String id;
  final String name;
}

abstract interface class AuthGateway {
  AuthSession? get session;
  Duration? get timeUntilExpiry;

  Future<AuthError?> authenticate({
    required AccessRole role,
    required String username,
    required String password,
    String? classroomCode,
  });

  AccessStatus authorize(AccessRole role, String classroomCode);
  Future<AuthSession?> restore();
  Future<StudentProfile> getProfile();
  Future<StudentProfile> saveProfile(
    StudentProfile profile, {
    required bool onboarding,
  });
  Future<List<TeacherClassroom>> getClassrooms();
  Future<AuthSession> switchClassroom(String classroomId);
  Future<void> signOut();
}

Map<AuthField, AuthError> validateAccessForm(
  String username,
  String password, {
  String? classroomCode,
  bool mock = false,
  bool localDemo = false,
}) {
  final errors = <AuthField, AuthError>{};
  if (username.trim().isEmpty) {
    errors[AuthField.username] = AuthError.requiredUsername;
  }
  if (password.isEmpty) {
    errors[AuthField.password] = AuthError.requiredPassword;
  } else if (classroomCode != null &&
      (mock
          ? !_strongEnough(password)
          : (password.runes.length < 15 || password.runes.length > 128) &&
                !(localDemo &&
                    RegExp(r'^[A-Za-z0-9]{6,128}$').hasMatch(password)))) {
    errors[AuthField.password] = AuthError.weakPassword;
  }
  if (classroomCode != null && classroomCode.trim().isEmpty) {
    errors[AuthField.classroomCode] = AuthError.requiredClassroomCode;
  }
  return errors;
}

bool _strongEnough(String password) {
  final digits = RegExp(r'[0-9٠-٩۰-۹]');
  return password.runes.length >= 8 &&
      digits.hasMatch(password) &&
      password.replaceAll(digits, '').trim().isNotEmpty;
}
