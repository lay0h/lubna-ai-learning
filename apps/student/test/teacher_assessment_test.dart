// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lubna_entry/auth.dart';
import 'package:lubna_entry/teacher_dashboard.dart';

void main() {
  testWidgets(
    'Teacher can open skill estimates separately from lesson mastery',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(1280, 900));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.pumpWidget(
        MaterialApp(
          home: Directionality(
            textDirection: TextDirection.rtl,
            child: TeacherDashboard(
              classrooms: const [TeacherClassroom('room', 'فصل تجريبي')],
              classroomId: 'room',
              request: (method, path, {body}) async {
                expect(method, 'GET');
                expect(path, 'classrooms/room/dashboard');
                return {
                  'summary': {'students': 1, 'active': 0},
                  'catalog': [],
                  'worlds': [],
                  'lessons': [],
                  'students': [
                    {
                      'id': 'pupil',
                      'name': 'طالب تجريبي',
                      'started': 0,
                      'completed': 0,
                      'mastered': 0,
                      'mastery_recorded': 0,
                      'graded': 0,
                      'correct': 0,
                      'support': [],
                      'lessons': [],
                      'assessment_skills': [
                        {
                          'title': 'معنى الكلمة',
                          'independent_observations': 2,
                          'mastery_probability': .68,
                        },
                      ],
                    },
                  ],
                };
              },
              switchClassroom: (_) async {},
              switching: false,
              onSignOut: () {},
              onSessionRejected: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(ChoiceChip, 'الطلاب'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('طالب تجريبي'));
      await tester.pumpAndSettle();
      expect(find.text('تقديرات المهارات'), findsOneWidget);
      expect(find.text('معنى الكلمة'), findsOneWidget);
      expect(find.textContaining('68٪ تقدير مبدئي'), findsOneWidget);
      expect(find.text('ما فيه نتيجة إتقان معتمدة بعد.'), findsOneWidget);
    },
  );
}
