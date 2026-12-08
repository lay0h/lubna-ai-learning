// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'auth.dart';
import 'entry_theme.dart';
import 'labna_brand.dart';
import 'learning/learning_gateway.dart';

enum _Section {
  overview('نظرة عامة', Icons.space_dashboard_outlined),
  approvals('طلبات الانتقال', Icons.upgrade_rounded),
  students('الطلاب', Icons.groups_outlined),
  controls('الصعوبة والواجبات', Icons.tune_rounded),
  history('سجل القرارات', Icons.history_rounded);

  const _Section(this.label, this.icon);
  final String label;
  final IconData icon;
}

class TeacherDashboard extends StatefulWidget {
  const TeacherDashboard({
    super.key,
    required this.classrooms,
    required this.classroomId,
    required this.request,
    required this.switchClassroom,
    required this.switching,
    required this.onSignOut,
    required this.onSessionRejected,
  });

  final List<TeacherClassroom> classrooms;
  final String classroomId;
  final LearningRequest request;
  final Future<void> Function(String) switchClassroom;
  final bool switching;
  final VoidCallback onSignOut, onSessionRejected;

  @override
  State<TeacherDashboard> createState() => _TeacherDashboardState();
}

class _TeacherDashboardState extends State<TeacherDashboard> {
  static const theme = EntryTheme(false);
  late Future<Map<String, dynamic>> report;
  String? studentId, assignment, message;
  DateTime? due;
  bool saving = false;
  _Section section = _Section.overview;
  final decisionIds = <(String, bool, String), String>{};

  String get classroom => 'classrooms/${widget.classroomId}';

  @override
  void initState() {
    super.initState();
    report = load();
  }

  Future<Map<String, dynamic>> load() async {
    try {
      return await widget.request('GET', '$classroom/dashboard');
    } on AuthApiException catch (error) {
      if (mounted &&
          const {'INVALID_SESSION', 'SESSION_EXPIRED'}.contains(error.code)) {
        widget.onSessionRejected();
      }
      rethrow;
    }
  }

  Future<void> save(
    String method,
    String route,
    Map<String, dynamic> body,
    String success,
  ) async {
    if (saving || widget.switching) return;
    setState(() {
      saving = true;
      message = null;
    });
    try {
      await widget.request(method, '$classroom/$route', body: body);
      final result = await load();
      if (mounted) {
        setState(() {
          report = Future.value(result);
          message = success;
          if (route == 'assignments') {
            assignment = null;
            due = null;
          }
        });
      }
    } on AuthApiException catch (error) {
      if (!mounted) return;
      if (const {'INVALID_SESSION', 'SESSION_EXPIRED'}.contains(error.code)) {
        widget.onSessionRejected();
      } else {
        setState(
          () => message = switch (error.code) {
            'BOUNDS_NOT_ORDERED' =>
              'الحد الأدنى لازم يكون أقل من الأعلى أو يساويه.',
            'BEYOND_BOUNDS' => 'المستوى المطلوب خارج حدود الفصل الحالية.',
            'ALREADY_DECIDED' => 'تم اتخاذ قرار لهذا الطلب. حدّث اللوحة لعرضه.',
            'ALREADY_ASSIGNED' => 'هذا الدرس موجود في واجبات الفصل.',
            _ => 'تعذّر إتمام الطلب. حدّث اللوحة وحاول مرة ثانية.',
          },
        );
      }
    } catch (_) {
      if (mounted) setState(() => message = 'تعذّر الاتصال. حاول مرة ثانية.');
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  Future<void> decide(Map<String, dynamic> approval, bool approve) async {
    final note = await showDialog<String>(
      context: context,
      builder: (_) => _DecisionDialog(approve: approve),
    );
    if (note == null || !mounted) return;
    final id = approval['id'] as String;
    final event = decisionIds.putIfAbsent((id, approve, note), newEvent);
    await save('POST', 'approvals/$id/decision', {
      'decision': approve ? 'approved' : 'rejected',
      'decision_id': event,
      'note': note,
    }, 'انحفظ القرار في سجل الفصل.');
  }

  @override
  Widget build(BuildContext context) => Theme(
    data: theme.data,
    child: Scaffold(
      body: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topRight,
            end: Alignment.bottomLeft,
            colors: [Color(0xffe7f6fc), Color(0xfff1f6fa), Color(0xfffcf3df)],
          ),
        ),
        child: SafeArea(
          child: LayoutBuilder(
            builder: (context, bounds) {
              final wide = bounds.maxWidth >= 930;
              final rail = _navigation(wide);
              final page = Align(
                alignment: Alignment.topCenter,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 1160),
                  child: _page(wide),
                ),
              );
              return wide
                  ? Row(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        SizedBox(width: 214, child: rail),
                        Expanded(child: page),
                      ],
                    )
                  : Column(
                      children: [
                        rail,
                        Expanded(child: page),
                      ],
                    );
            },
          ),
        ),
      ),
    ),
  );

  Widget _navigation(bool wide) {
    final logout = TextButton.icon(
      onPressed: saving || widget.switching ? null : widget.onSignOut,
      icon: const Icon(Icons.logout_rounded),
      label: const Text('تسجيل الخروج'),
    );
    final tabs = _Section.values
        .map(
          (item) => Padding(
            padding: const EdgeInsets.all(3),
            child: ChoiceChip(
              avatar: Icon(item.icon, size: 19),
              label: Text(item.label, style: theme.heading(15)),
              selected: item == section,
              onSelected: (_) => setState(() => section = item),
            ),
          ),
        )
        .toList();
    return ColoredBox(
      color: const Color(0xfff9f6fd),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: wide
            ? Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const LabnaWordmark(width: 100),
                  Text('لوحة المعلم', style: theme.heading(17)),
                  const SizedBox(height: 18),
                  Expanded(
                    child: ListView(
                      children: [
                        for (final tab in tabs)
                          Align(
                            alignment: AlignmentDirectional.centerStart,
                            child: tab,
                          ),
                      ],
                    ),
                  ),
                  logout,
                ],
              )
            : Column(
                children: [
                  Row(
                    children: [
                      const LabnaWordmark(width: 82),
                      const Spacer(),
                      logout,
                    ],
                  ),
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(children: tabs),
                  ),
                ],
              ),
      ),
    );
  }

  Widget _page(bool wide) => ListView(
    key: PageStorageKey(section),
    padding: EdgeInsets.fromLTRB(wide ? 30 : 14, 18, wide ? 30 : 14, 44),
    children: [
      Semantics(
        header: true,
        child: Text(section.label, style: theme.heading(wide ? 38 : 30)),
      ),
      const SizedBox(height: 10),
      Wrap(
        spacing: 8,
        runSpacing: 4,
        children: [
          for (final room in widget.classrooms)
            ChoiceChip(
              label: Text(room.name, style: theme.heading(15)),
              selected: room.id == widget.classroomId,
              onSelected:
                  saving || widget.switching || room.id == widget.classroomId
                  ? null
                  : (_) => widget.switchClassroom(room.id),
            ),
        ],
      ),
      if (widget.switching || saving) const LinearProgressIndicator(),
      if (message case final status?)
        Semantics(liveRegion: true, child: Text(status)),
      const SizedBox(height: 14),
      FutureBuilder(
        future: report,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const LinearProgressIndicator(
              semanticsLabel: 'جارٍ تحميل لوحة الفصل',
            );
          }
          if (snapshot.hasError) {
            return _Panel(
              title: 'تعذّر تحميل الفصل',
              child: TextButton(
                onPressed: () => setState(() => report = load()),
                child: const Text('إعادة المحاولة'),
              ),
            );
          }
          final data = snapshot.requireData;
          final students = records(data['students']);
          final controls = data['controls'] as Map<String, dynamic>?;
          final schedule = records(data['catalog']);
          return switch (section) {
            _Section.overview => _overview(data, students, controls, schedule),
            _Section.students => Column(
              children: [
                _students(students),
                _lessons(records(data['lessons'])),
              ],
            ),
            _ =>
              controls == null
                  ? const Text(
                      'أدوات إدارة الفصل تحتاج تحديث قاعدة بيانات اللوحة.',
                    )
                  : _controls(controls, schedule),
          };
        },
      ),
    ],
  );

  static String accuracy(Map values) {
    final graded = values['graded'] as int;
    final correct = values['correct'] as int;
    return graded == 0 ? '—' : '${(correct / graded * 100).round()}٪';
  }

  Widget _overview(
    Map<String, dynamic> data,
    List<Map<String, dynamic>> students,
    Map<String, dynamic>? controls,
    List<Map<String, dynamic>> catalog,
  ) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      _summary(
        data['summary'] as Map,
        records(controls?['pending'] ?? const []).length,
        controls != null,
      ),
      _worlds(records(data['worlds']), students.length),
      _classWall(students, catalog),
      if (controls != null)
        _Panel(
          title: 'طلبات تنتظر قرارك',
          child: TextButton(
            onPressed: () => setState(() => section = _Section.approvals),
            child: Text(
              'طلبات الانتقال (${records(controls['pending']).length})',
            ),
          ),
        ),
    ],
  );

  Widget _summary(Map values, int pending, bool controlsReady) => _Panel(
    title: 'الأداء العام',
    child: LayoutBuilder(
      builder: (_, bounds) {
        final columns = bounds.maxWidth >= 620 ? 4 : 2;
        final width = (bounds.maxWidth - (columns - 1) * 10) / columns;
        return Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            for (final (label, value, tone) in [
              (
                'بدأوا الرحلة',
                '${values['active']}/${values['students']}',
                const Color(0xffd6f5e6),
              ),
              (
                'متوسط الإكمال',
                rate(values['completion_rate'] as num?),
                EntryTheme.peach,
              ),
              (
                'طلبات تنتظر قرارك',
                controlsReady ? '$pending' : '—',
                const Color(0xffffe3d5),
              ),
              (
                'قد يحتاجون مساعدة',
                '${values['support_count'] ?? 0}',
                EntryTheme.lilac,
              ),
            ])
              SizedBox(
                width: width,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: tone,
                    borderRadius: BorderRadius.circular(18),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(value, style: theme.heading(29)),
                        Text(label),
                      ],
                    ),
                  ),
                ),
              ),
          ],
        );
      },
    ),
  );

  String rate(num? value) => value == null ? '—' : '${(value * 100).round()}٪';

  Widget _worlds(List<Map<String, dynamic>> worlds, int students) => _Panel(
    title: 'التقدّم حسب العالم',
    child: worlds.isEmpty
        ? const Text('تظهر العوالم عند إتاحة الدروس للفصل.')
        : LayoutBuilder(
            builder: (_, bounds) {
              final columns = bounds.maxWidth >= 790
                  ? 5
                  : bounds.maxWidth >= 550
                  ? 3
                  : 2;
              final width = (bounds.maxWidth - (columns - 1) * 10) / columns;
              return Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  for (final world in worlds)
                    SizedBox(
                      width: width,
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          color: switch (world['id']) {
                            'discover_ai' => const Color(0xffeee7fb),
                            'visual_intelligence' => const Color(0xffddf3fc),
                            'language_lab' => const Color(0xffe1f5e9),
                            'ai_detective' => const Color(0xfffbeadc),
                            _ => const Color(0xfffbe5f1),
                          },
                          borderRadius: BorderRadius.circular(18),
                        ),
                        child: Padding(
                          padding: const EdgeInsets.all(10),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Image.asset(
                                'assets/worlds/${switch (world['id']) {
                                  'discover_ai' => 'town',
                                  'visual_intelligence' => 'vision',
                                  'language_lab' => 'library',
                                  'ai_detective' => 'detective',
                                  _ => 'studio',
                                }}.webp',
                                height: 76,
                                width: double.infinity,
                                fit: BoxFit.contain,
                                excludeFromSemantics: true,
                              ),
                              Text(
                                world['title'] as String,
                                style: theme.heading(16),
                              ),
                              Text(
                                'أكملوا ${rate(students == 0 ? null : (world['completed'] as int) / (students * (world['lessons'] as int)))}',
                              ),
                              Text(
                                'أتقنوا ${rate(world['mastery_recorded'] == 0 ? null : (world['mastered'] as int) / (world['mastery_recorded'] as int))}',
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
  );

  Widget _classWall(
    List<Map<String, dynamic>> students,
    List<Map<String, dynamic>> catalog,
  ) => _Panel(
    title: 'جدار الفصل',
    child: students.isEmpty
        ? const Text('ما فيه طلاب في هذا الفصل.')
        : Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'كل لَبِنة تمثّل درسًا. الأخضر إتقان مسجّل، والأصفر إكمال.',
              ),
              const SizedBox(height: 10),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    for (final student in students.take(30))
                      _wallColumn(student, catalog),
                  ],
                ),
              ),
              if (students.length > 30)
                TextButton(
                  onPressed: () => setState(() => section = _Section.students),
                  child: const Text('عرض جميع الطلاب'),
                ),
            ],
          ),
  );

  Widget _wallColumn(
    Map<String, dynamic> student,
    List<Map<String, dynamic>> catalog,
  ) {
    final lessons = {
      for (final lesson in records(student['lessons'])) lesson['id']: lesson,
    };
    return SizedBox(
      width: 75,
      child: Column(
        children: [
          for (final entry in catalog)
            Tooltip(
              message:
                  '${entry['title']} · ${lessons[entry['id']]?['mastery'] == true
                      ? 'أتقن'
                      : lessons[entry['id']]?['completed'] == true
                      ? 'أكمل'
                      : 'باقي'}',
              child: Container(
                margin: const EdgeInsets.only(bottom: 3),
                width: 36,
                height: 8,
                decoration: BoxDecoration(
                  color: lessons[entry['id']]?['mastery'] == true
                      ? const Color(0xff138b78)
                      : lessons[entry['id']]?['completed'] == true
                      ? EntryTheme.sunshine
                      : const Color(0xffe5ebf1),
                  borderRadius: BorderRadius.circular(3),
                ),
              ),
            ),
          Text(
            student['name'] as String,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
          ),
          Text('${student['completed']}/${catalog.length}'),
        ],
      ),
    );
  }

  Widget _students(List<Map<String, dynamic>> students) {
    final selected = students.where((s) => s['id'] == studentId).firstOrNull;
    final skillEstimates = records(selected?['assessment_skills'] ?? const []);
    return _Panel(
      title: 'الطلاب',
      child: students.isEmpty
          ? const Text('ما فيه طلاب مسجّلين في هذا الفصل.')
          : Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final student in [
                  ...students.where(
                    (student) => records(student['support']).isNotEmpty,
                  ),
                  ...students.where(
                    (student) => records(student['support']).isEmpty,
                  ),
                ])
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const CircleAvatar(
                      child: Icon(Icons.person_outline_rounded),
                    ),
                    selected: student['id'] == studentId,
                    trailing: const Icon(Icons.chevron_left_rounded),
                    onTap: () => setState(
                      () => studentId = studentId == student['id']
                          ? null
                          : student['id'] as String,
                    ),
                    title: Text(student['name'] as String),
                    subtitle: Text(
                      student['started'] == 0
                          ? 'ما بدأ الرحلة'
                          : '${student['completed']} مكتمل · ${student['mastered']} إتقان مسجّل',
                    ),
                  ),
                if (selected != null) ...[
                  const Divider(),
                  Text('مستوى ${selected['name']}', style: theme.heading(22)),
                  const SizedBox(height: 6),
                  Text(
                    selected['graded'] == 0
                        ? 'ما فيه إجابات مستقلة مقيّمة بعد.'
                        : 'دقة الإجابات المستقلة ${accuracy(selected)} (${selected['correct']} من ${selected['graded']}).',
                  ),
                  Text(
                    selected['mastery_recorded'] == 0
                        ? 'ما فيه نتيجة إتقان معتمدة بعد.'
                        : 'الإتقان المسجّل في ${selected['mastered']} من ${selected['mastery_recorded']} درس مقيّم.',
                  ),
                  for (final signal in records(selected['support']))
                    Text(
                      'مراجعة مقترحة · ${signal['title']} (${signal['independent_errors']} إجابات مستقلة تحتاج مراجعة)',
                    ),
                  if (skillEstimates.isNotEmpty) ...[
                    const Divider(),
                    Text('تقديرات المهارات', style: theme.heading(20)),
                    for (final skill in skillEstimates)
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(skill['title'] as String),
                        subtitle: Text(
                          skill['mastery_probability'] == null
                              ? 'تحتاج إجابة مستقلة لتقدير المهارة'
                              : '${rate(skill['mastery_probability'])} تقدير مبدئي · ${skill['independent_observations']} إجابات مستقلة',
                        ),
                      ),
                  ],
                  for (final lesson in records(selected['lessons']))
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(lesson['title'] as String),
                      subtitle: Text(
                        [
                          if (lesson['world'] case final String name) name,
                          lesson['completed'] == true ? 'مكتمل' : 'قيد التعلّم',
                          if (lesson['mastery'] == true) 'إتقان مسجّل',
                        ].join(' · '),
                      ),
                    ),
                ],
              ],
            ),
    );
  }

  Widget _lessons(List<Map<String, dynamic>> lessons) => _Panel(
    title: 'تقدّم الفصل في الدروس',
    child: lessons.isEmpty
        ? const Text('يظهر تقدّم الدروس هنا بعد ما يبدأ الطلاب.')
        : Column(
            children: [
              for (final lesson in lessons)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(lesson['title'] as String),
                  subtitle: Text(
                    '${lesson['completed']} أكملوا · ${lesson['started'] - lesson['completed']} قيد التعلّم',
                  ),
                  trailing: Text(accuracy(lesson)),
                ),
            ],
          ),
  );

  Widget _controls(
    Map<String, dynamic> controls,
    List<Map<String, dynamic>> catalog,
  ) {
    final bounds = (controls['bounds'] as Map).cast<String, int>();
    final pending = records(controls['pending']);
    final assigned = records(controls['assignments']);
    final audit = records(controls['audit']);
    final available = catalog
        .where(
          (lesson) => !assigned.any((row) => row['lesson_id'] == lesson['id']),
        )
        .toList();
    final enabled = !saving && !widget.switching;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (section == _Section.controls) ...[
          _Panel(
            title: 'حدود الصعوبة',
            child: _BoundsForm(
              key: ValueKey((bounds['minimum'], bounds['maximum'])),
              minimum: bounds['minimum']!,
              maximum: bounds['maximum']!,
              enabled: enabled,
              onSave: (min, max) => save('PUT', 'bounds', {
                'minimum': min,
                'maximum': max,
              }, 'انحفظت حدود الصعوبة.'),
            ),
          ),
          _Panel(
            title: 'الواجبات',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (available.isNotEmpty) ...[
                  DropdownButtonFormField<String>(
                    key: ValueKey(assignment),
                    initialValue:
                        available.any((item) => item['id'] == assignment)
                        ? assignment
                        : null,
                    isExpanded: true,
                    decoration: const InputDecoration(labelText: 'درس جديد'),
                    items: [
                      for (final item in available)
                        DropdownMenuItem(
                          value: item['id'] as String,
                          child: Text(
                            item['title'] as String,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: enabled
                        ? (value) => setState(() => assignment = value)
                        : null,
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    children: [
                      TextButton.icon(
                        onPressed: enabled
                            ? () async {
                                final today = DateUtils.dateOnly(
                                  DateTime.now(),
                                );
                                final value = await showDatePicker(
                                  context: context,
                                  initialDate:
                                      due == null || due!.isBefore(today)
                                      ? today
                                      : due,
                                  firstDate: today,
                                  lastDate: DateTime(2100),
                                );
                                if (mounted && value != null) {
                                  setState(() => due = value);
                                }
                              }
                            : null,
                        icon: const Icon(Icons.calendar_today_outlined),
                        label: Text(
                          due == null ? 'تاريخ التسليم (اختياري)' : date(due!),
                        ),
                      ),
                      if (due != null)
                        TextButton(
                          onPressed: enabled
                              ? () => setState(() => due = null)
                              : null,
                          child: const Text('إزالة التاريخ'),
                        ),
                      FilledButton(
                        onPressed: enabled && assignment != null
                            ? () => save('POST', 'assignments', {
                                'lesson_id': assignment,
                                if (due case final dueDate?)
                                  'due_date': dueDate
                                      .toIso8601String()
                                      .split('T')
                                      .first,
                              }, 'تم تعيين الدرس للفصل.')
                            : null,
                        child: const Text('عيّن الدرس'),
                      ),
                    ],
                  ),
                ],
                if (assigned.isEmpty) const Text('ما فيه واجبات معيّنة بعد.'),
                for (final item in assigned)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(item['title'] as String),
                    subtitle: item['due_date'] == null
                        ? null
                        : Text(
                            date(DateTime.parse(item['due_date'] as String)),
                          ),
                  ),
              ],
            ),
          ),
        ],
        if (section == _Section.approvals)
          _Panel(
            title: 'طلبات تنتظر قرارك',
            child: pending.isEmpty
                ? const Text('ما فيه طلبات تنتظر قرارك.')
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (final approval in pending) ...[
                        Text(
                          '${approval['student_name']}',
                          style: theme.heading(19),
                        ),
                        if (approval['scope'] == 'world') ...[
                          Text(
                            '${approval['from_world_title']} ← ${approval['to_world_title']}',
                          ),
                          Text(
                            'أكمل ${approval['completed_stations']} من ${approval['total_stations']} محطات',
                          ),
                          for (final skill in records(approval['assessment_skills']))
                            if (skill['mastery_probability'] case final num estimate)
                              Text(
                                '${skill['title']} · ${rate(estimate)} تقدير مبدئي · ${skill['independent_observations']} إجابات مستقلة',
                              ),
                        ] else
                          Text(
                            'المستوى ${approval['from_level']} ← المستوى ${approval['to_level']}',
                          ),
                        if (approval['mastery_probability']
                            case final num estimate)
                          Text('تقدير الإتقان ${rate(estimate)}'),
                        if (approval['independent_observations']
                            case final int count)
                          Text('$count من الإجابات المستقلة'),
                        if (approval['reason'] case final String reason)
                          Text(reason),
                        if (approval['beyond_bounds'] == true)
                          const Text(
                            'المستوى المطلوب خارج حدود الفصل الحالية.',
                          ),
                        Wrap(
                          spacing: 8,
                          children: [
                            FilledButton(
                              onPressed:
                                  enabled && approval['beyond_bounds'] != true
                                  ? () => decide(approval, true)
                                  : null,
                              child: const Text('موافقة'),
                            ),
                            TextButton(
                              onPressed: enabled
                                  ? () => decide(approval, false)
                                  : null,
                              child: const Text('رفض'),
                            ),
                          ],
                        ),
                        const Divider(),
                      ],
                    ],
                  ),
          ),
        if (section == _Section.history)
          _Panel(
            title: 'سجل القرارات',
            child: audit.isEmpty
                ? const Text('ما فيه قرارات مسجّلة بعد.')
                : Column(
                    children: [
                      for (final event in audit)
                        ListTile(
                          contentPadding: EdgeInsets.zero,
                          title: Text(switch (event['kind']) {
                            'bounds-set' => 'تحديث حدود الصعوبة',
                            'lesson-assigned' => 'تعيين درس',
                            'approval-requested' => 'طلب موافقة',
                            'approval-approved' => 'موافقة على الطلب',
                            'approval-rejected' => 'رفض الطلب',
                            _ => 'إجراء في الفصل',
                          }),
                          subtitle: Text(
                            [
                              (event['actor_name'] as String?) ??
                                  (event['kind'] == 'approval-requested'
                                      ? ((event['details'] as Map)['scope'] == 'world'
                                            ? 'رحلة لَبِنة'
                                            : 'المحرك التكيفي')
                                      : 'المعلم'),
                              if (event['student_name']
                                  case final String student)
                                student,
                              _timestamp(event['at'] as String),
                              if ((event['details'] as Map)['title']
                                  case final String title)
                                title,
                              if ((event['details'] as Map)['reason']
                                  case final String reason)
                                reason,
                              if ((event['details'] as Map)['after']
                                  case final Map<String, dynamic> bounds)
                                'من المستوى ${bounds['minimum']} إلى ${bounds['maximum']}',
                              if ((event['details'] as Map)['note']
                                  case final String note when note.isNotEmpty)
                                note,
                            ].join(' · '),
                          ),
                        ),
                    ],
                  ),
          ),
      ],
    );
  }

  String date(DateTime value) =>
      MaterialLocalizations.of(context).formatCompactDate(value);

  String _timestamp(String value) {
    final local = DateTime.parse(value).toLocal();
    final time = MaterialLocalizations.of(context)
        .formatTimeOfDay(TimeOfDay.fromDateTime(local));
    return '${date(local)} · $time';
  }
}

class _Panel extends StatelessWidget {
  const _Panel({required this.title, required this.child});
  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 16),
    child: Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(17),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Semantics(
              header: true,
              child: Text(title, style: const EntryTheme(false).heading(24)),
            ),
            const SizedBox(height: 9),
            child,
          ],
        ),
      ),
    ),
  );
}

class _BoundsForm extends StatefulWidget {
  const _BoundsForm({
    super.key,
    required this.minimum,
    required this.maximum,
    required this.enabled,
    required this.onSave,
  });
  final int minimum, maximum;
  final bool enabled;
  final void Function(int, int) onSave;

  @override
  State<_BoundsForm> createState() => _BoundsFormState();
}

class _BoundsFormState extends State<_BoundsForm> {
  late int minimum = widget.minimum;
  late int maximum = widget.maximum;

  Widget field(String label, int value, ValueChanged<int> choose) => SizedBox(
    width: 136,
    child: DropdownButtonFormField<int>(
      initialValue: value,
      decoration: InputDecoration(labelText: label),
      items: [
        for (final level in [1, 2, 3])
          DropdownMenuItem(value: level, child: Text('$level')),
      ],
      onChanged: widget.enabled
          ? (level) => setState(() => choose(level!))
          : null,
    ),
  );

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Wrap(
        spacing: 8,
        runSpacing: 8,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          field('الحد الأدنى', minimum, (value) => minimum = value),
          field('الحد الأعلى', maximum, (value) => maximum = value),
          FilledButton(
            onPressed:
                widget.enabled &&
                    minimum <= maximum &&
                    (minimum != widget.minimum || maximum != widget.maximum)
                ? () => widget.onSave(minimum, maximum)
                : null,
            child: const Text('حفظ الحدود'),
          ),
        ],
      ),
      if (minimum > maximum)
        const Text('الحد الأدنى لازم يكون أقل من الأعلى أو يساويه.'),
    ],
  );
}

class _DecisionDialog extends StatefulWidget {
  const _DecisionDialog({required this.approve});
  final bool approve;

  @override
  State<_DecisionDialog> createState() => _DecisionDialogState();
}

class _DecisionDialogState extends State<_DecisionDialog> {
  final note = TextEditingController();

  @override
  void dispose() {
    note.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.approve ? 'تأكيد الموافقة' : 'تأكيد الرفض'),
    content: TextField(
      controller: note,
      maxLength: 200,
      decoration: const InputDecoration(labelText: 'ملاحظة (اختيارية)'),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('إلغاء'),
      ),
      FilledButton(
        onPressed: () => Navigator.pop(context, note.text.trim()),
        child: const Text('حفظ القرار'),
      ),
    ],
  );
}
