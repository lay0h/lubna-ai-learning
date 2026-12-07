import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:web/web.dart' as web;

import 'api_auth.dart';
import 'auth.dart';
import 'main.dart';

void main() {
  if (!kDebugMode ||
      !const {'127.0.0.1', '::1', 'localhost'}.contains(Uri.base.host)) {
    throw UnsupportedError('The Welcome preview is local-only.');
  }

  const previewHome = String.fromEnvironment(
    'LABNA_WELCOME_HOME',
    defaultValue: '../',
  );
  void returnToRoles() => web.window.location.replace(
    Uri.base.resolve(previewHome).replace(fragment: 'Roles').toString(),
  );

  final role = switch (Uri.base.queryParameters['role']) {
    'student' => AccessRole.student,
    'teacher' => AccessRole.teacher,
    _ => null,
  };
  if (role == null) {
    returnToRoles();
    return;
  }

  const teacherSchool = String.fromEnvironment('LABNA_WELCOME_TEACHER_SCHOOL');
  runApp(
    LubnaApp(
      initialRole: role,
      auth: role == AccessRole.teacher && teacherSchool.isNotEmpty
          ? ApiAuth(school: teacherSchool)
          : null,
      onReturnToWelcome: returnToRoles,
    ),
  );
}
