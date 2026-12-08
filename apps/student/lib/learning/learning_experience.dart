// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../auth.dart';
import '../entry_theme.dart';
import '../labna_brand.dart';
import 'learning_gateway.dart';
import 'lesson_shell.dart';
import 'world_map.dart';
import 'world_hub.dart';
import 'world_theme.dart';

class LearningExperience extends StatefulWidget {
  const LearningExperience({
    super.key,
    required this.request,
    required this.avatar,
    required this.onExit,
    required this.onSessionRejected,
    this.onWardrobe,
    this.initialWorld,
  });
  final LearningRequest request;
  final Widget avatar;
  final VoidCallback onExit, onSessionRejected;
  final VoidCallback? onWardrobe;
  final String? initialWorld;

  @override
  State<LearningExperience> createState() => _LearningExperienceState();
}

class _LearningExperienceState extends State<LearningExperience> {
  List<Map<String, dynamic>> worlds = [];
  int focused = 0;
  final mapMemory = PageStorageBucket();
  final nodeSelections = <String, int>{};
  bool reduceMotion = false;
  bool map = false, busy = true;
  String? error;
  Map<String, dynamic>? progress;

  @override
  void initState() {
    super.initState();
    load();
  }

  @override
  void dispose() {
    super.dispose();
  }

  Future<void> load() async {
    try {
      final response = await widget.request('GET', 'worlds');
      if (mounted) {
        setState(() {
          worlds = records(response['worlds']);
          if (!map && focused == 0) {
            final current = worlds.indexWhere(
              (world) =>
                  records(world['lessons'])
                      .any((node) => node['state'] == 'current'),
            );
            if (current >= 0) focused = current;
          }
          if (widget.initialWorld case final String id) {
            final index = worlds.indexWhere((world) => world['id'] == id);
            if (index >= 0) {
              focused = index;
              map = true;
            }
          }
          error = null;
          busy = false;
        });
      }
    } catch (e) {
      failed(e);
    }
  }

  void failed(Object exception) {
    if (!mounted) return;
    if (exception is AuthApiException &&
        [
          'SESSION_EXPIRED',
          'INVALID_SESSION',
          'ACCESS_DENIED',
        ].contains(exception.code)) {
      widget.onSessionRejected();
      return;
    }
    setState(() {
      busy = false;
      error = 'تعذّر تحميل الرحلة. حاول مرة أخرى.';
    });
  }

  Future<void> open(String key) async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final response = await widget.request('POST', 'lessons/$key/start');
      if (mounted) {
        setState(() {
          progress = response;
          busy = false;
        });
      }
    } catch (e) {
      failed(e);
    }
  }

  void back() {
    if (progress != null) {
      setState(() {
        progress = null;
      });
      load();
    } else if (map) {
      setState(() => map = false);
    } else {
      widget.onExit();
    }
  }

  @override
  Widget build(BuildContext context) {
    final world = worlds.isEmpty ? null : worlds[focused];
    final theme = WorldTheme.forId(world?['id'] as String? ?? 'discover_ai');
    final hub = !map && progress == null;
    final completed = worlds
        .expand((world) => records(world['lessons']))
        .where((node) => node['state'] == 'completed')
        .length;
    return MediaQuery(
      data: MediaQuery.of(context).copyWith(
        disableAnimations:
            MediaQuery.disableAnimationsOf(context) || reduceMotion,
      ),
      child: PopScope(
        canPop: false,
        onPopInvokedWithResult: (popped, _) {
          if (!popped) back();
        },
        child: Scaffold(
          backgroundColor: const Color(0xffd6f5e6),
          appBar: AppBar(
            backgroundColor: hub ? EntryTheme.sky : theme.glow,
            foregroundColor: EntryTheme.navy,
            leading: IconButton(
              onPressed: back,
              tooltip: 'رجوع إلى الرحلة',
              icon: const Icon(Icons.arrow_back_rounded),
            ),
            title: Text(
              progress != null
                  ? (progress!['lesson'] as Map)['title'] as String
                  : map
                  ? world!['title'] as String
                  : 'رحلتي',
            ),
            actions: [
              if (hub) ...[
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 6),
                  child: Center(
                    child: Semantics(
                      label: 'الأنشطة المكتملة: $completed',
                      excludeSemantics: true,
                      child: Text('$completed ✓'),
                    ),
                  ),
                ),
                if (widget.onWardrobe case final open?)
                  TextButton.icon(
                    onPressed: open,
                    icon: const Icon(Icons.checkroom_outlined),
                    label: const Text('خزانتي'),
                  )
                else
                  IconButton(
                    tooltip: 'ملفي',
                    onPressed: widget.onExit,
                    icon: const Icon(Icons.account_circle_outlined),
                  ),
                IconButton(
                  tooltip: 'الإعدادات',
                  icon: const Icon(Icons.settings_outlined),
                  onPressed: showSettings,
                ),
              ],
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 14),
                child: LabnaWordmark(width: 66),
              ),
            ],
          ),
          body: SafeArea(
            top: false,
            child: Center(
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  maxWidth: map ? 960 : double.infinity,
                ),
                child: Column(
                  children: [
                    if (busy) const LinearProgressIndicator(),
                    if (error != null)
                      Semantics(
                        liveRegion: true,
                        child: ListTile(
                          title: Text(error!),
                          trailing: TextButton(
                            onPressed: load,
                            child: const Text('إعادة المحاولة'),
                          ),
                        ),
                      ),
                    Expanded(
                      child: progress != null
                          ? LessonShell(
                              progress: progress!,
                              request: widget.request,
                              avatar: widget.avatar,
                              theme: theme,
                              onExit: back,
                              onSessionRejected: widget.onSessionRejected,
                            )
                          : world == null
                          ? const SizedBox.shrink()
                          : map
                          ? PageStorage(
                              bucket: mapMemory,
                              child: TweenAnimationBuilder<double>(
                                duration:
                                    MediaQuery.disableAnimationsOf(context) ||
                                        reduceMotion
                                    ? Duration.zero
                                    : const Duration(milliseconds: 300),
                                tween: Tween(begin: .96, end: 1),
                                curve: Curves.easeOutCubic,
                                builder: (context, scale, child) =>
                                    Transform.scale(scale: scale, child: child),
                                child: WorldMap(
                                  key: ValueKey(world['id']),
                                  world: world,
                                  avatar: widget.avatar,
                                  selection: nodeSelections[world['id']],
                                  onSelect: (index) =>
                                      nodeSelections[world['id'] as String] =
                                          index,
                                  onOpen: open,
                                ),
                              ),
                            )
                          : WorldHub(
                              worlds: worlds,
                              focused: focused,
                              avatar: widget.avatar,
                              onOpen: (index) => setState(() {
                                focused = index;
                                map = true;
                              }),
                            ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  void showSettings() {
    showDialog<void>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('إعدادات الرحلة'),
        children: [
          SimpleDialogOption(
            onPressed: () {
              setState(() => reduceMotion = !reduceMotion);
              Navigator.pop(context);
            },
            child: Text(
              reduceMotion ? 'استخدم إعداد الحركة في الجهاز' : 'تقليل الحركة',
            ),
          ),
        ],
      ),
    );
  }
}
