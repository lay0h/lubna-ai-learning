// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'auth.dart';
import 'entry_theme.dart';
import 'learning/learning_gateway.dart';

class ChapterReward {
  const ChapterReward({
    required this.id,
    required this.chapter,
    required this.name,
    required this.accessory,
    required this.tint,
    required this.icon,
  });

  final String id, chapter, name, accessory, tint;
  final IconData icon;

  Color get color => Color(int.parse('ff${tint.substring(1)}', radix: 16));
}

const _styles = {
  'discover_ai': (
    'discovery-gem',
    Icons.explore,
    [
      ('بلّورة الاكتشاف', '#ffb74f'),
      ('بلّورة الفضول', '#f288ad'),
      ('بلّورة الأمان', '#70cfa4'),
      ('بلّورة المستكشف', '#ffcb62'),
    ],
  ),
  'visual_intelligence': (
    'pixel-prism',
    Icons.view_in_ar,
    [
      ('منشور البكسل', '#86a4fa'),
      ('منشور الألوان', '#65ccdf'),
      ('منشور العدسة', '#7ddfe8'),
      ('منشور الضوء', '#9a8aea'),
      ('منشور الرؤية', '#a3cfff'),
    ],
  ),
  'language_lab': (
    'word-tablet',
    Icons.auto_stories,
    [
      ('لوح الكلمات', '#84d6ae'),
      ('لوح المكتبة', '#43bc9d'),
      ('لوح المعنى', '#91d1bb'),
      ('لوح الحكاية', '#75c8c9'),
      ('لوح اللغة', '#9dd9b5'),
    ],
  ),
  'ai_detective': (
    'evidence-compass',
    Icons.track_changes,
    [
      ('بوصلة المحقّق', '#f0b669'),
      ('بوصلة الأدلة', '#db9470'),
      ('بوصلة القضية', '#ffc28c'),
      ('بوصلة التحقق', '#e8a567'),
      ('بوصلة السر', '#ef896c'),
    ],
  ),
  'prompt_lab': (
    'ideas-capsule',
    Icons.lightbulb_outline,
    [
      ('كبسولة الأفكار', '#f1a0c7'),
      ('كبسولة التفاصيل', '#c19bec'),
      ('كبسولة التركيب', '#b998f3'),
      ('كبسولة المحاولة', '#e987bd'),
      ('كبسولة المبتكر', '#dca7ed'),
    ],
  ),
};

List<ChapterReward> completedChapterRewards(Map<String, dynamic> roadmap) {
  final rewards = <ChapterReward>[];
  final seen = <String>{};
  for (final world in records(roadmap['worlds'])) {
    final styles = _styles[world['id']];
    if (styles == null) continue;
    for (final (index, chapter) in records(world['lessons']).indexed) {
      final id = chapter['id'];
      final title = chapter['title'];
      if (chapter['state'] != 'completed' ||
          id is! String ||
          title is! String ||
          !seen.add('${world['id']}/$id')) {
        continue;
      }
      final (accessory, icon, items) = styles;
      final (name, tint) = items[index % items.length];
      rewards.add(
        ChapterReward(
          id: '${world['id']}/$id',
          chapter: title,
          name: name,
          accessory: accessory,
          tint: tint,
          icon: icon,
        ),
      );
    }
  }
  return rewards;
}

class WardrobeScreen extends StatefulWidget {
  const WardrobeScreen({
    super.key,
    required this.request,
    required this.avatar,
    required this.onBack,
    required this.onEdit,
    required this.onSignOut,
    required this.onSessionRejected,
    this.initialReward,
  });

  final LearningRequest request;
  final Widget Function(ChapterReward?) avatar;
  final VoidCallback onBack, onEdit, onSignOut, onSessionRejected;
  final String? initialReward;

  @override
  State<WardrobeScreen> createState() => _WardrobeScreenState();
}

class _WardrobeScreenState extends State<WardrobeScreen> {
  late Future<List<ChapterReward>> rewards;
  ChapterReward? trying;
  final modelKey = GlobalKey();

  @override
  void initState() {
    super.initState();
    rewards = loadRewards();
  }

  Future<List<ChapterReward>> loadRewards() async {
    try {
      final items = completedChapterRewards(
        await widget.request('GET', 'worlds'),
      );
      if (mounted && widget.initialReward != null) {
        for (final reward in items) {
          if (reward.id != widget.initialReward) continue;
          setState(() => trying = reward);
          break;
        }
      }
      return items;
    } on AuthApiException catch (error) {
      if (mounted &&
          const {
            'ACCESS_DENIED',
            'INVALID_SESSION',
            'SESSION_EXPIRED',
          }.contains(error.code)) {
        widget.onSessionRejected();
      }
      rethrow;
    }
  }

  void tryOn(ChapterReward reward) {
    setState(() => trying = trying?.id == reward.id ? null : reward);
    if (trying == null) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final modelContext = modelKey.currentContext;
      if (modelContext != null) {
        Scrollable.ensureVisible(
          modelContext,
          duration: MediaQuery.disableAnimationsOf(modelContext)
              ? Duration.zero
              : const Duration(milliseconds: 240),
          curve: Curves.easeOut,
          alignmentPolicy: ScrollPositionAlignmentPolicy.keepVisibleAtStart,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    const theme = EntryTheme(false);
    return Theme(
      data: theme.data,
      child: Scaffold(
        body: EntryBackdrop(
          palette: theme,
          scene: EntryScene.wardrobe,
          child: SafeArea(
            child: Align(
              alignment: Alignment.topCenter,
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1040),
                child: LayoutBuilder(
                  builder: (context, viewport) {
                    final wide = viewport.maxWidth >= 760;
                    final model = Container(
                      key: modelKey,
                      height: wide ? 420 : 255,
                      width: double.infinity,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(30),
                        gradient: const RadialGradient(
                          center: Alignment(0, -.45),
                          radius: .85,
                          colors: [
                            Colors.white,
                            Color(0xffffedb9),
                            Color(0xffffd678),
                          ],
                        ),
                        boxShadow: const [
                          BoxShadow(
                            color: Color(0xffe5ba62),
                            offset: Offset(0, 5),
                          ),
                        ],
                      ),
                      child: Column(
                        children: [
                          Expanded(child: widget.avatar(trying)),
                          if (trying case final reward?)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 12),
                              child: TextButton(
                                onPressed: () => setState(() => trying = null),
                                child: Text('إنهاء تجربة ${reward.name}'),
                              ),
                            ),
                        ],
                      ),
                    );
                    final achievements = Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Semantics(
                          header: true,
                          child: Text('مكافآت المحطات', style: theme.heading(27)),
                        ),
                        const SizedBox(height: 12),
                        FutureBuilder<List<ChapterReward>>(
                          future: rewards,
                          builder: (context, snapshot) {
                            if (snapshot.connectionState !=
                                ConnectionState.done) {
                              return const LinearProgressIndicator(
                                semanticsLabel: 'تحميل الإنجازات',
                              );
                            }
                            if (snapshot.hasError) {
                              return ListTile(
                                title: const Text('تعذّر تحميل الإنجازات.'),
                                trailing: TextButton(
                                  onPressed: () =>
                                      setState(() => rewards = loadRewards()),
                                  child: const Text('إعادة المحاولة'),
                                ),
                              );
                            }
                            final items = snapshot.data ?? const [];
                            if (items.isEmpty) {
                              return const EntrySpeech(
                                palette: theme,
                                child: Text(
                                  'كمّل أول محطة عشان تفتح إكسسوارًا جديدًا.',
                                ),
                              );
                            }
                            return Column(
                              spacing: 10,
                              children: [
                                for (final reward in items)
                                  _RewardTile(
                                    reward: reward,
                                    selected: trying?.id == reward.id,
                                    onPress: () => tryOn(reward),
                                  ),
                              ],
                            );
                          },
                        ),
                        const SizedBox(height: 24),
                        EntryRaisedButton(
                          onPressed: widget.onEdit,
                          child: const Text(
                            'تعديل رفيقي',
                            style: TextStyle(
                              fontSize: 17,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                        TextButton(
                          onPressed: widget.onSignOut,
                          child: const Text('تسجيل الخروج'),
                        ),
                      ],
                    );
                    return SingleChildScrollView(
                      padding: EdgeInsets.symmetric(
                        horizontal: wide ? 30 : 19,
                        vertical: 16,
                      ),
                      child: Column(
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text('خزانتي', style: theme.heading(32)),
                              ),
                              TextButton.icon(
                                onPressed: widget.onBack,
                                icon: const Icon(Icons.arrow_forward_rounded),
                                label: const Text('رجوع'),
                              ),
                            ],
                          ),
                          const SizedBox(height: 16),
                          if (wide)
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              spacing: 26,
                              children: [
                                Expanded(child: model),
                                Expanded(child: achievements),
                              ],
                            )
                          else ...[
                            model,
                            const SizedBox(height: 25),
                            achievements,
                          ],
                        ],
                      ),
                    );
                  },
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RewardTile extends StatelessWidget {
  const _RewardTile({
    required this.reward,
    required this.selected,
    required this.onPress,
  });

  final ChapterReward reward;
  final bool selected;
  final VoidCallback onPress;

  @override
  Widget build(BuildContext context) => Semantics(
    selected: selected,
    child: Material(
      color: selected ? const Color(0xffe4f7ee) : Colors.white,
      borderRadius: BorderRadius.circular(20),
      child: ListTile(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        leading: CircleAvatar(
          backgroundColor: reward.color,
          foregroundColor: EntryTheme.navy,
          child: Icon(reward.icon),
        ),
        title: Text(reward.name, style: const EntryTheme(false).heading(17)),
        subtitle: Text(reward.chapter),
        trailing: Text(selected ? 'على لَبِنة' : 'جرّب'),
        onTap: onPress,
      ),
    ),
  );
}
