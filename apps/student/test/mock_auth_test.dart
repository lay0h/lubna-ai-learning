import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:lubna_entry/auth.dart';
import 'package:lubna_entry/mock_auth.dart';

void main() {
  test('valid scope allowed, cross-role and cross-class denied', () async {
    final auth = MockAuth(connect: () async {});
    const classroom = MockAuth.classroomCode;

    for (final role in AccessRole.values) {
      final otherRole = role == AccessRole.student
          ? AccessRole.teacher
          : AccessRole.student;
      expect(
        await auth.authenticate(
          role: otherRole,
          username: role.name,
          password: MockAuth.demoPassword,
        ),
        AuthError.invalidCredentials,
      );
      expect(auth.authorize(role, classroom), AccessStatus.signedOut);

      expect(
        await auth.authenticate(
          role: role,
          username: role.name,
          password: MockAuth.demoPassword,
        ),
        isNull,
      );
      expect(auth.authorize(role, classroom), AccessStatus.allowed);
      expect(auth.authorize(otherRole, classroom), AccessStatus.wrongRole);
      expect(auth.authorize(role, 'LUBNA5'), AccessStatus.wrongClassroom);

      auth.signOut();
      expect(auth.authorize(role, classroom), AccessStatus.signedOut);
    }
  });

  test('expiration boundary denies a previously valid session', () async {
    var now = DateTime.utc(2026, 12, 4);
    final auth = MockAuth(
      now: () => now,
      sessionDuration: const Duration(minutes: 1),
      connect: () async {},
    );
    await auth.authenticate(
      role: AccessRole.student,
      username: 'student',
      password: MockAuth.demoPassword,
    );
    now = auth.session!.expiresAt.subtract(const Duration(microseconds: 1));
    expect(
      auth.authorize(AccessRole.student, MockAuth.classroomCode),
      AccessStatus.allowed,
    );
    now = auth.session!.expiresAt;
    expect(
      auth.authorize(AccessRole.student, MockAuth.classroomCode),
      AccessStatus.expired,
    );
  });

  test('sign-out invalidates an in-flight authentication request', () async {
    final connection = Completer<void>();
    final auth = MockAuth(connect: () => connection.future);
    final request = auth.authenticate(
      role: AccessRole.student,
      username: 'student',
      password: MockAuth.demoPassword,
    );
    auth.signOut();
    connection.complete();
    await request;
    expect(auth.session, isNull);
  });
}
