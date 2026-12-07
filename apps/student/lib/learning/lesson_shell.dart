// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../auth.dart';
import '../entry_theme.dart';
import 'learning_gateway.dart';
import 'world_theme.dart';

class LessonShell extends StatefulWidget {
  const LessonShell({
    super.key,
    required this.progress,
    required this.request,
    required this.avatar,
    required this.theme,
    required this.onExit,
    required this.onSessionRejected,
  });
  final Map<String, dynamic> progress;
  final LearningRequest request;
  final Widget avatar;
  final WorldTheme theme;
  final VoidCallback onExit, onSessionRejected;

  @override
  State<LessonShell> createState() => _LessonShellState();
}

class _LessonShellState extends State<LessonShell> {
  late Map<String, dynamic> progress = widget.progress;
  Map<String, dynamic> get lesson => (progress['lesson'] as Map).cast();
  List<Map<String, dynamic>> get items => records(lesson['items']);
  String get base => 'progress/${progress['id']}';
  List get tried => progress['tried'] as List;
  List get correct => progress['correct'] as List;
  String? selected, feedback, error;
  List<int> rgb = [0, 0, 0];
  bool busy = false;
  Map<String, dynamic>? pending;
  final scroll = ScrollController();

  bool get isRgb => lesson['adapter'] == 'rgb';
  Map<String, dynamic> get item {
    final done = isRgb ? correct : tried;
    final next = items.firstWhere(
      (entry) => !done.contains(entry['id']),
      orElse: () => items.first,
    );
    return items.firstWhere(
      (entry) => entry['id'] == selected,
      orElse: () => next,
    );
  }

  Future<void> send(
    String method,
    String path, {
    Map<String, dynamic>? data,
  }) async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final response = await widget.request(method, path, body: data);
      if (!mounted) return;
      setState(() {
        if (response['progress'] case final Map saved) {
          progress = saved.cast();
          feedback = response['feedback'] as String;
          pending = null;
        } else {
          progress = response;
          feedback = null;
        }
      });
    } on AuthApiException catch (e) {
      if (!mounted) return;
      if ([
        'SESSION_EXPIRED',
        'INVALID_SESSION',
        'ACCESS_DENIED',
      ].contains(e.code)) {
        widget.onSessionRejected();
      } else {
        setState(() {
          error = e.code == 'PROGRESS_CHANGED'
              ? 'تغيّر التقدّم. حدّث الصفحة.'
              : 'تعذّر حفظ الإجابة.';
          pending = null;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => error = 'انقطع الاتصال. أعد المحاولة لحفظ إجابتك.');
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  void submit(Object answer) {
    if (busy || pending != null) return;
    pending = {
      'event': newEvent(),
      'revision': progress['revision'],
      'item': item['id'],
      'answer': answer,
    };
    send('POST', '$base/attempts', data: pending);
  }

  void scene(String id) => send(
    'PATCH',
    '$base/checkpoint',
    data: {'revision': progress['revision'], 'scene': id},
  );

  @override
  void dispose() {
    scroll.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scenes = records(lesson['scenes']);
    final sceneIndex = scenes.indexWhere(
      (entry) => entry['id'] == progress['scene'],
    );
    final active = scenes[sceneIndex];
    final next = sceneIndex + 1 < scenes.length
        ? scenes[sceneIndex + 1]['id'] as String
        : null;
    final previous = sceneIndex > 0
        ? scenes[sceneIndex - 1]['id'] as String
        : null;
    final isActivity = active['activity'] != null;
    final count = (isRgb ? correct : tried).length;
    return LayoutBuilder(
      builder: (context, box) {
        final companion = SizedBox(
          height: box.maxWidth > 620 ? 285 : 120,
          child: widget.avatar,
        );
        final content = Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (busy) const LinearProgressIndicator(),
            Semantics(
              label: 'تقدّم النشاط: $count من ${items.length}',
              child: LinearProgressIndicator(value: count / items.length),
            ),
            const SizedBox(height: 12),
            Semantics(
              header: true,
              child: Text(
                lesson['objective'] as String,
                style: Theme.of(context).textTheme.titleLarge,
              ),
            ),
            const SizedBox(height: 12),
            if (error != null) Semantics(liveRegion: true, child: Text(error!)),
            if (error != null)
              TextButton(
                onPressed: busy
                    ? null
                    : () {
                        final attempt = pending;
                        if (attempt != null) {
                          send('POST', '$base/attempts', data: attempt);
                        } else {
                          send('GET', base);
                        }
                      },
                child: const Text('إعادة المحاولة'),
              ),
            if (!isActivity) ...[
              if (active['dialogue'] case final String dialogue) Text(dialogue),
              const SizedBox(height: 8),
              if (active['prompt'] case final String prompt) Text(prompt),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: busy
                    ? null
                    : next == null
                    ? widget.onExit
                    : () => scene(next),
                child: Text(
                  next == null ? 'العودة إلى الخريطة' : 'ابدأ التجربة',
                ),
              ),
            ] else ...[
              Text(lesson['note'] as String),
              const SizedBox(height: 7),
              Text(lesson['instructions'] as String),
              const SizedBox(height: 14),
              Wrap(
                spacing: 6,
                runSpacing: 5,
                children: [
                  for (var i = 0; i < items.length; i++)
                    ChoiceChip(
                      label: Text(
                        isRgb ? items[i]['prompt'] as String : '${i + 1}',
                      ),
                      tooltip: isRgb ? null : items[i]['prompt'] as String,
                      avatar: correct.contains(items[i]['id'])
                          ? const Icon(Icons.check, size: 17)
                          : null,
                      selected: item['id'] == items[i]['id'],
                      onSelected: busy || pending != null
                          ? null
                          : (_) => setState(() {
                              selected = items[i]['id'] as String;
                              feedback = null;
                            }),
                    ),
                ],
              ),
              const SizedBox(height: 13),
              if (isRgb)
                rgbControls()
              else ...[
                Text(
                  item['prompt'] as String,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 7),
                for (final option in records(lesson['options']))
                  OutlinedButton(
                    onPressed: busy || pending != null
                        ? null
                        : () => submit(option['id'] as String),
                    child: Text(option['label'] as String),
                  ),
              ],
              if (feedback != null)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Semantics(
                    liveRegion: true,
                    child: Text(
                      feedback!,
                      style: TextStyle(
                        color: widget.theme.ink,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                ),
              const SizedBox(height: 12),
              if (progress['activityCompleted'] == true ||
                  progress['completed'] == true) ...[
                EntrySpeech(
                  palette: const EntryTheme(false),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.auto_awesome,
                        color: EntryTheme.orangeDepth,
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(switch (progress['mastery']) {
                          true => 'اكتمل النشاط وتحقّق معيار الإتقان.',
                          false => 'اكتمل النشاط. يمكنك إعادة المحاولة.',
                          _ => 'اكتمل النشاط التدريبي.',
                        }),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: widget.onExit,
                  child: const Text('العودة إلى الخريطة'),
                ),
              ],
              if (previous != null)
                TextButton(
                  onPressed: busy || pending != null
                      ? null
                      : () => scene(previous),
                  child: const Text('هدف النشاط'),
                ),
            ],
            if (next != null && active['optional'] == true)
              TextButton(
                onPressed: busy ? null : () => scene(next),
                child: const Text('تخطي'),
              ),
          ],
        );
        return EntryBackdrop(
          palette: const EntryTheme(false),
          scene: EntryScene.lesson,
          child: SingleChildScrollView(
            controller: scroll,
            padding: const EdgeInsets.all(19),
            child: box.maxWidth > 620
                ? Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: companion),
                      const SizedBox(width: 25),
                      Expanded(flex: 2, child: content),
                    ],
                  )
                : Column(children: [companion, content]),
          ),
        );
      },
    );
  }

  Widget rgbControls() {
    final target = (item['target'] as List).cast<int>();
    Widget swatch(String label, List<int> channels) => Expanded(
      child: Column(
        children: [
          Container(
            height: 49,
            decoration: BoxDecoration(
              color: Color.fromARGB(255, channels[0], channels[1], channels[2]),
              border: Border.all(color: const Color(0xff786286)),
              borderRadius: BorderRadius.circular(16),
            ),
          ),
          Text(
            '$label · ${channels.join(" / ")}',
            textDirection: TextDirection.rtl,
          ),
        ],
      ),
    );
    return Column(
      children: [
        Row(
          children: [
            swatch('الهدف', target),
            const SizedBox(width: 10),
            swatch('لونك', rgb),
          ],
        ),
        for (final (index, name) in ['أحمر', 'أخضر', 'أزرق'].indexed)
          Row(
            children: [
              SizedBox(width: 44, child: Text(name)),
              Expanded(
                child: Slider(
                  value: rgb[index].toDouble(),
                  max: 255,
                  divisions: 255,
                  label: '${rgb[index]}',
                  semanticFormatterCallback: (value) =>
                      '$name ${value.round()}',
                  onChanged: busy || pending != null
                      ? null
                      : (value) => setState(() => rgb[index] = value.round()),
                ),
              ),
              SizedBox(width: 32, child: Text('${rgb[index]}')),
            ],
          ),
        FilledButton(
          onPressed: busy || pending != null
              ? null
              : () => submit(List<int>.of(rgb)),
          child: const Text('تحقّق من اللون'),
        ),
      ],
    );
  }
}
