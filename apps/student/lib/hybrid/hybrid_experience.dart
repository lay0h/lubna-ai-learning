import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../auth.dart';
import '../companion_assets.dart';
import '../learning/learning_gateway.dart';
import '../wardrobe_screen.dart';
import 'hybrid_platform.dart';

class HybridExperience extends StatefulWidget {
  const HybridExperience({
    super.key,
    required this.request,
    required this.avatar,
    required this.onExit,
    required this.onSessionRejected,
    this.onWardrobe,
    this.cvRequest,
    this.studentName,
  });

  final LearningRequest request;
  final LearningRequest? cvRequest;
  final Map<String, dynamic> avatar;
  final VoidCallback onExit, onSessionRejected;
  final ValueChanged<String?>? onWardrobe;
  final String? studentName;

  @override
  State<HybridExperience> createState() => _HybridExperienceState();
}

class _HybridExperienceState extends State<HybridExperience> {
  final channel = newEvent();
  String? document, avatar, error;
  List<dynamic>? worlds;
  Object? achievements;
  Map<String, dynamic>? progress;
  Map<String, dynamic>? pending;
  bool busy = false;
  bool discoveryPreview = false;
  bool tutorPreview = false;
  bool tutorResearchRequired = false;
  bool microAvailable = false;
  String? microActive;
  ({String operation, String event})? microRetry;
  bool engagementResearch = false;
  static const hostedCameraResearch =
      kIsWeb &&
      kReleaseMode &&
      bool.fromEnvironment('LABNA_T14_HOSTED_CAMERA') &&
      String.fromEnvironment('T01_SCHOOL_SLUG') == 'synthetic-render';
  static const localCameraResearch =
      kIsWeb && kDebugMode && bool.fromEnvironment('LABNA_T14_RESEARCH_CAMERA');
  static const researchEnabled = hostedCameraResearch || localCameraResearch;
  static const fullJourneyPreview = bool.fromEnvironment(
    'LABNA_FULL_JOURNEY_PREVIEW',
  );
  static const enableDiscovery =
      fullJourneyPreview || bool.fromEnvironment('LABNA_DISCOVERY_PREVIEW');
  final discoveryState = <String, Map<String, dynamic>>{};
  final discoveryRetry = <String, Map<String, dynamic>>{};
  final detectiveState = <String, Map<String, dynamic>>{};
  final detectiveRetry = <String, Map<String, dynamic>>{};
  final promptLabState = <String, Map<String, dynamic>>{};
  final promptLabRetry = <String, Map<String, dynamic>>{};
  static const protocolVersion = 1;
  static const asset = 'assets/worlds/hybrid_experience.html';

  @override
  void initState() {
    super.initState();
    load();
  }

  Future<void> load() async {
    setState(() => error = null);
    try {
      final assets = await Future.wait([
        rootBundle.loadString(asset),
        CompanionAssets.loadSandboxDocument(),
      ]);
      final data = await widget.request('GET', 'worlds');
      if (enableDiscovery) {
        try {
          discoveryPreview =
              (await widget.request(
                'GET',
                'discovery-preview/v1/status',
              ))['enabled'] ==
              true;
        } catch (_) {
          discoveryPreview = false;
        }
      }
      if (mounted) {
        setState(() {
          document = assets[0];
          avatar = assets[1];
          worlds = publicWorlds(data);
          achievements = data['achievements'];
          tutorPreview = data['tutorPreview'] == true;
          tutorResearchRequired = data['tutorResearchRequired'] == true;
          microAvailable = data['microAvailable'] == true;
          engagementResearch =
              researchEnabled && data['engagementResearch'] == true;
        });
      }
    } catch (exception) {
      if (mounted) setState(() => error = translate(exception));
    }
  }

  String translate(Object exception) {
    if (exception is AuthApiException) {
      final cvMessage = switch (exception.code) {
        'CV_STORAGE_NOT_CONFIGURED' ||
        'CV_DATASET_UNAVAILABLE' => 'صور التدريب غير متاحة في هذي النسخة الآن.',
        'CV_ACTIVITY_UNAVAILABLE' ||
        'CV_SERVICE_UNAVAILABLE' => 'مختبر التدريب غير متاح الآن.',
        'CV_TRAINING_QUEUE_FULL' => 'المختبر مشغول. جرّب بعد شوي.',
        'CV_DATASET_INVALID' => 'راجع الصور اللي اخترتها وجرّب مرة ثانية.',
        'CV_COMPARISON_INVALID' =>
          'ما قدرنا نقارن التدريبين بنفس صور الاختبار.',
        'CV_EXPERIMENT_REQUIRED' => 'كمّل التجربة قبل ما تنتقل للتحدي.',
        _ => null,
      };
      if (cvMessage != null) return cvMessage;
      if (const {
        'SESSION_EXPIRED',
        'INVALID_SESSION',
        'ACCESS_DENIED',
      }.contains(exception.code)) {
        scheduleMicrotask(() {
          if (mounted) widget.onSessionRejected();
        });
        return 'انتهت الجلسة. سجّل الدخول مجددًا.';
      }
      if (exception.code == 'PROGRESS_CHANGED') {
        return 'تغيّر تقدّمك. أعد فتح التحدي ثم حاول مجددًا.';
      }
      if (exception.code == 'CHALLENGE_CHANGED') {
        return 'افتح المهمة من جديد عشان تكمل من آخر خطوة.';
      }
      final worldMessage = switch (exception.code) {
        'WORLD_PREREQUISITES_REQUIRED' => 'أكمل العالم السابق أولًا.',
        'TEACHER_APPROVAL_REQUIRED' => 'بانتظار موافقة المعلم',
        'TEACHER_APPROVAL_REJECTED' => 'لم يوافق المعلم',
        'TEACHER_CONTROLS_UNAVAILABLE' => 'الموافقة غير متاحة الآن.',
        _ => null,
      };
      if (worldMessage != null) return worldMessage;
      if (exception.code == 'ASSESSMENT_UNAVAILABLE') {
        return 'التحديات الإضافية غير متاحة الآن.';
      }
      if (exception.code == 'REFLECTION_ALREADY_SAVED') {
        return 'فكرتك وصلت لَلَبِنة من قبل.';
      }
      if (exception.code == 'DISCOVERY_INSUFFICIENT') {
        return 'ما بقي موقف جديد يناسب الشروط. اختر مرحلة أخرى أو راجع المشرف.';
      }
      if (exception.code == 'PROGRESS_CHANGED') {
        return 'تغيّر تقدمك. ارجع للمحطة وافتح التحدي من جديد.';
      }
      if (exception.code == 'INVALID_TRANSITION') {
        return 'كمّل الخطوة الحالية قبل ما تنتقل للي بعدها.';
      }
      if (exception.code == 'INVALID_ACTIVITY_RESPONSE') {
        return 'اختيارك ما يطابق التحدي. راجع الخيارات وحاول مرة ثانية.';
      }
      if (exception.code == 'NO_MORE_HINTS') {
        return 'خلصت التلميحات هنا. جرّب بنفسك أو انتقل للمحاولة التالية.';
      }
      if (const {
        'CONTENT_VERSION_MISMATCH',
        'CONTENT_UNAVAILABLE',
        'RELEASE_UNAVAILABLE',
      }.contains(exception.code)) {
        return 'تعذّر فتح إصدار هذه المحطة. ارجع للخريطة وحاول مرة ثانية.';
      }
    }
    return 'تعذّر تحميل رحلة لَبِنة. حاول مرة أخرى.';
  }

  // Expose only reviewed curriculum and the active student's activity state.
  Map<String, dynamic> publicProgress(Map<String, dynamic> value) => {
    for (final key in const {
      'release',
      'scene',
      'lesson',
      'tried',
      'correct',
      'mastery',
      'activityCompleted',
      'completed',
      'evidenceKind',
      'itemState',
      'activeItem',
      'vision',
      'skillCandidate',
    })
      key: value[key],
  };

  bool playable(String key) => (worlds ?? []).any(
    (world) => (world['lessons'] as List).any(
      (node) => node['id'] == key && node['playable'] == true,
    ),
  );

  List<Map<String, dynamic>> publicWorlds(Map<String, dynamic> roadmap) {
    final rewards = {
      for (final reward in completedChapterRewards(roadmap)) reward.id: reward,
    };
    return [
      for (final world in records(roadmap['worlds']))
        {
          ...world,
          'lessons': [
            for (final lesson in records(world['lessons']))
              {
                ...lesson,
                if (rewards["${world['id']}/${lesson['id']}"]
                    case final reward?)
                  'reward': {
                    'id': reward.id,
                    'name': reward.name,
                    'accessory': reward.accessory,
                    'tint': reward.tint,
                  },
              },
          ],
        },
    ];
  }

  Future<Object?> execute(Map<String, dynamic> message) async {
    final action = message['action'];
    switch (action) {
      case 'micro-next':
      case 'micro-attempt':
      case 'micro-hint':
      case 'micro-reflection':
        return executeMicro(message);
      case 'adaptive-recommendation':
        final lesson = message['lesson'];
        if (!microAvailable ||
            lesson is! String ||
            !RegExp(r'^[a-z0-9][a-z0-9-]{0,79}$').hasMatch(lesson)) {
          throw const FormatException();
        }
        return widget.request('GET', 'adaptive/lessons/$lesson');
      case 'cv':
        return executeCV(message);
      case 'tutor-question':
        final question = message['question'];
        final world = message['world'];
        final turnId = message['turn_id'];
        if (!tutorPreview ||
            tutorResearchRequired ||
            message.keys.any(
              (key) => !const {
                'channel',
                'id',
                'version',
                'action',
                'question',
                'world',
                'turn_id',
              }.contains(key),
            ) ||
            question is! String ||
            question.trim().length < 2 ||
            question.length > 300 ||
            (turnId != null &&
                (turnId is! String ||
                    turnId.length != 36 ||
                    !RegExp(
                      r'^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$',
                    ).hasMatch(turnId))) ||
            (world != null &&
                !(worlds ?? []).any((entry) => entry['id'] == world))) {
          throw const FormatException();
        }
        return widget.request(
          'POST',
          'tutor/v1/question',
          body: {
            'question': question.trim(),
            'world': ?world,
            'turn_id': ?turnId,
          },
        );
      case 'language-student':
        return executeDiscovery(message, preview: false, language: true);
      case 'discovery':
        return executeDiscovery(message);
      case 'discovery-student':
        return executeDiscovery(message, preview: false);
      case 'detective-v2':
        return executeDetective(message);
      case 'prompt-lab-v2':
        return executePromptLab(message);
      case 'worlds':
        return worlds = publicWorlds(await widget.request('GET', 'worlds'));
      case 'journey':
        final data = await widget.request('GET', 'worlds');
        worlds = publicWorlds(data);
        return {'worlds': worlds, 'achievements': data['achievements']};
      case 'preview-reset':
        if (!fullJourneyPreview) throw const FormatException();
        await widget.request('POST', 'learning/preview/reset');
        discoveryState.clear();
        discoveryRetry.clear();
        detectiveState.clear();
        detectiveRetry.clear();
        promptLabState.clear();
        promptLabRetry.clear();
        progress = null;
        pending = null;
        return worlds = publicWorlds(await widget.request('GET', 'worlds'));
      case 'close':
        progress = null;
        pending = null;
        microActive = null;
        microRetry = null;
        return null;
      case 'exit':
        widget.onExit();
        return null;
      case 'wardrobe':
        final open = widget.onWardrobe;
        if (open == null) throw const FormatException();
        final reward = message['reward'];
        if (reward == null) {
          open(null);
          return null;
        }
        if (reward is! String ||
            !(worlds ?? []).any(
              (world) => (world['lessons'] as List).any(
                (lesson) =>
                    lesson['state'] == 'completed' &&
                    (lesson['reward'] as Map?)?['id'] == reward,
              ),
            )) {
          throw const FormatException();
        }
        open(reward);
        return null;
      case 'start':
        final key = message['lesson'];
        if (key is! String ||
            !RegExp(r'^[a-z0-9-]{1,64}$').hasMatch(key) ||
            !playable(key)) {
          throw const FormatException();
        }
        final state = await widget.request('POST', 'lessons/$key/start');
        progress = state;
        pending = null;
        return publicProgress(state);
    }

    final state = progress;
    if (state == null) throw const FormatException();
    final resource = 'progress/${state['id']}';
    switch (action) {
      case 'resume':
        final next = await widget.request('GET', resource);
        progress = next;
        return publicProgress(next);
      case 'result':
        return widget.request('GET', '$resource/result');
      case 'checkpoint':
        final scene = message['scene'];
        final lesson = state['lesson'] as Map;
        final run = message['runId'];
        final comparison = message['comparisonId'];
        if (scene is! String ||
            !(lesson['scenes'] as List).any((entry) => entry['id'] == scene) ||
            (run != null && (lesson['lab'] != 'training' || !cvUuid(run))) ||
            (comparison != null &&
                (lesson['lab'] != 'comparison' || !cvUuid(comparison)))) {
          throw const FormatException();
        }
        final next = await widget.request(
          'PATCH',
          '$resource/checkpoint',
          body: {
            'revision': state['revision'],
            'scene': scene,
            'runId': ?run,
            'comparisonId': ?comparison,
          },
        );
        progress = next;
        pending = null;
        return publicProgress(next);
      case 'hint':
      case 'answer':
        final lesson = state['lesson'] as Map;
        final item = message['item'];
        final choice = message['choice'];
        final resolution = message['resolution'];
        if (resolution != null &&
            (state['release'] != '1.1.0' ||
                item != 'resolution-guess' ||
                !const {4, 8, 16, 32, 64}.contains(resolution))) {
          throw const FormatException();
        }
        final activeScene = (lesson['scenes'] as List).firstWhere(
          (scene) => scene['id'] == state['scene'],
        ) as Map;
        if (activeScene['activity'] != lesson['activity'] ||
            item is! String ||
            !(lesson['items'] as List).any(
              (candidate) => candidate['id'] == item,
            )) {
          throw const FormatException();
        }
        if (action == 'answer' &&
            !(choice is String && choice.isNotEmpty && choice.length <= 64 ||
                choice is List &&
                    choice.length == 3 &&
                    choice.every(
                      (channel) =>
                          channel is int && channel >= 0 && channel <= 255,
                    ))) {
          throw const FormatException();
        }
        final fields = <String, dynamic>{
          'item': item,
          if (action == 'answer') 'answer': choice,
          if (action == 'answer' && resolution != null)
            'resolution': resolution,
        };
        final operation = jsonEncode([action, fields]);
        final retry = pending;
        final submission = retry != null && retry['operation'] == operation
            ? (retry['body'] as Map).cast<String, dynamic>()
            : <String, dynamic>{
                'event': newEvent(),
                'revision': state['revision'],
                ...fields,
              };
        pending = {'operation': operation, 'body': submission};
        final result = await widget.request(
          'POST',
          '$resource/${action == 'answer' ? 'attempts' : 'hints'}',
          body: submission,
        );
        final next = (result['progress'] as Map).cast<String, dynamic>();
        pending = null;
        progress = next;
        return {
          if (action == 'answer') ...{
            'answer': choice,
            'correct': result['correct'],
            'feedback': result['feedback'],
          } else
            'hint': result['hint'],
          'progress': publicProgress(next),
        };
      default:
        throw const FormatException();
    }
  }

  Future<Object?> executeMicro(Map<String, dynamic> message) async {
    if (!microAvailable) throw const FormatException();
    final action = message['action'];
    if (action == 'micro-next') {
      final skill = message['skill'];
      final after = message['after'];
      final interest = message['interest'];
      final lesson = message['lesson'];
      if (skill is! String ||
          !RegExp(r'^(DA-01|VI-02|t13-[a-z-]{1,40})$').hasMatch(skill) ||
          (after != null && after != microActive) ||
          (lesson != null &&
              (lesson is! String ||
                  !RegExp(r'^[a-z0-9][a-z0-9-]{0,79}$').hasMatch(lesson))) ||
          (interest != null &&
              interest != 'gaming' &&
              interest != 'football')) {
        throw const FormatException();
      }
      final served = await widget.request(
        'POST',
        'micro/skills/$skill/next',
        body: {
          'after': ?after,
          'practice': message['practice'] == true,
          'interest': ?interest,
          'lesson_id': ?lesson,
        },
      );
      if (served['id'] case final String id) {
        microActive = id;
        microRetry = null;
      }
      return served;
    }

    final id = microActive;
    if (id == null || message['challenge'] != id) throw const FormatException();
    final fields = <String, dynamic>{};
    final String path;
    switch (action) {
      case 'micro-attempt':
        final answers = message['answers'];
        bool option(Object? value) =>
            value is String && RegExp(r'^[a-z0-9]{1,8}$').hasMatch(value);
        if (answers is! Map ||
            answers.isEmpty ||
            answers.length > 3 ||
            answers.entries.any(
              (entry) =>
                  !option(entry.key) ||
                  !(option(entry.value) ||
                      entry.value is List &&
                          (entry.value as List).length <= 3 &&
                          (entry.value as List).every(option)),
            )) {
          throw const FormatException();
        }
        fields['answers'] = answers;
        path = 'attempts';
      case 'micro-hint':
        path = 'hints';
      case 'micro-reflection':
        final text = message['text'];
        if (text is! String || text.trim().isEmpty || text.length > 220) {
          throw const FormatException();
        }
        fields['text'] = text;
        path = 'reflection';
      default:
        throw const FormatException();
    }
    final operation = jsonEncode([action, id, fields]);
    final retry = microRetry;
    final event = retry != null && retry.operation == operation
        ? retry.event
        : newEvent();
    microRetry = (operation: operation, event: event);
    final response = await widget.request(
      'POST',
      'micro/assignments/$id/$path',
      body: {'event': event, ...fields},
    );
    microRetry = null;
    return response;
  }

  Future<Object?> executeDiscovery(
    Map<String, dynamic> message, {
    bool preview = true,
    bool language = false,
  }) async {
    final stage = message['stage'];
    final command = message['command'];
    final value = message['value'];
    final interests = message['interests'];
    if ((preview && !discoveryPreview) ||
        stage is! String ||
        !(language
                ? const {
                    'll-01',
                    'patterns',
                    'context',
                    'prediction',
                    'll-transfer',
                    'journey',
                  }
                : const {
                    'ai-around-me',
                    'human-vs-ai',
                    'responsible-ai',
                    'explorer-challenge',
                  })
            .contains(stage) ||
        !(language
                ? const {
                    'start',
                    'resume',
                    'next',
                    'back',
                    'choose',
                    'split',
                    'tokenize',
                    'order',
                    'word',
                    'neighbor',
                    'predict',
                    'compare',
                    'guided',
                    'compare-word',
                    'inspect',
                    'card',
                    'example',
                    'clue',
                    'hint',
                    'switch',
                    'clarify',
                    'guess',
                    'round-next',
                    'switch-book',
                    'reply-next',
                    'reply-reset',
                    'select-starter',
                    'answer',
                    'restart',
                  }
                : preview
                ? const {
                    'start',
                    'resume',
                    'next',
                    'answer',
                    'reset',
                    'scene',
                    'reassess',
                  }
                : const {
                    'start',
                    'resume',
                    'next',
                    'answer',
                    'restart',
                    'explain',
                  })
            .contains(command) ||
        (!preview &&
            (!(language && stage == 'journey') && !playable(stage) ||
                interests != null)) ||
        (value != null && (value is! String || value.length > 64)) ||
        (interests != null &&
            (interests is! List ||
                interests.length > 8 ||
                interests.any((item) => item is! String)))) {
      throw const FormatException();
    }
    final request = <String, dynamic>{
      'command': command,
      'value': ?value,
      'interests': ?interests,
    };
    final cacheKey = language
        ? 'language:$stage'
        : (preview ? 'preview:$stage' : 'student:$stage');
    if (!const {'start', 'reset', 'resume'}.contains(command)) {
      final signature = jsonEncode(request);
      final retry = discoveryRetry[cacheKey];
      if (retry != null && retry['signature'] == signature) {
        request.addAll((retry['body'] as Map).cast<String, dynamic>());
      } else {
        request.addAll({
          'event': newEvent(),
          'revision': discoveryState[cacheKey]?['revision'],
        });
        discoveryRetry[cacheKey] = {
          'signature': signature,
          'body': Map.of(request),
        };
      }
    }
    final response = await widget.request(
      'POST',
      language
          ? 'language/v1/$stage'
          : (preview ? 'discovery-preview/v1/$stage' : 'discovery/v1/$stage'),
      body: request,
    );
    discoveryRetry.remove(cacheKey);
    discoveryState[cacheKey] = response;
    return response;
  }

  Future<Map<String, dynamic>> executeDetective(
    Map<String, dynamic> message,
  ) async {
    final stage = message['stage'];
    final command = message['command'];
    final value = message['value'];
    const stations = {'science', 'visual', 'numbers'};
    const stationCommands = {'start', 'resume', 'reveal', 'answer', 'next'};
    if (stage is! String ||
        command is! String ||
        !(stations.contains(stage) || stage == 'secret') ||
        (stage == 'secret'
            ? !const {'resume', 'open'}.contains(command)
            : !stationCommands.contains(command)) ||
        (command == 'answer'
            ? value is! String ||
                  !const {
                    'supported',
                    'incorrect',
                    'unsupported',
                  }.contains(value)
            : value != null) ||
        (stage != 'science' && value == 'unsupported') ||
        !playable('t11v2-$stage')) {
      throw const FormatException();
    }
    final body = <String, dynamic>{'command': command, 'value': ?value};
    final cacheKey = 'detective:$stage';
    if (stage != 'secret' && !const {'start', 'resume'}.contains(command)) {
      final signature = jsonEncode(body);
      final retry = detectiveRetry[cacheKey];
      if (retry != null && retry['signature'] == signature) {
        body.addAll((retry['body'] as Map).cast<String, dynamic>());
      } else {
        body.addAll({
          'event': newEvent(),
          'revision': detectiveState[stage]?['revision'],
        });
        detectiveRetry[cacheKey] = {
          'signature': signature,
          'body': Map.of(body),
        };
      }
    }
    final response = await widget.request(
      'POST',
      stage == 'secret'
          ? 'detective/v2/secret'
          : 'detective/v2/stations/$stage',
      body: body,
    );
    detectiveRetry.remove(cacheKey);
    detectiveState[stage] = response;
    return response;
  }

  Future<Map<String, dynamic>> executePromptLab(
    Map<String, dynamic> message,
  ) async {
    final stage = message['stage'];
    final command = message['command'];
    const stages = {
      'different-prompts',
      'add-context',
      'create-prompt',
      'prompt-coach',
      'refine-compare',
    };
    const commands = {
      'different-prompts': {'start', 'resume', 'reveal', 'answer', 'next'},
      'add-context': {'start', 'resume', 'reveal', 'answer', 'resend', 'next'},
      'create-prompt': {'start', 'resume', 'send', 'next'},
      'prompt-coach': {'start', 'resume', 'hint', 'practice-step', 'next'},
      'refine-compare': {
        'start',
        'resume',
        'lock-independent',
        'justification',
        'complete',
      },
    };
    const allowedKeys = {
      'channel',
      'id',
      'version',
      'action',
      'stage',
      'command',
      'item',
      'value',
      'selections',
      'criteria',
    };
    final item = message['item'];
    final value = message['value'];
    final rawSelections = message['selections'];
    final rawCriteria = message['criteria'];
    if (message.keys.any((key) => !allowedKeys.contains(key)) ||
        stage is! String ||
        !stages.contains(stage) ||
        command is! String ||
        !commands[stage]!.contains(command) ||
        (command == 'answer'
            ? value is! String ||
                  !RegExp(r'^[a-zA-Z0-9_-]{1,48}$').hasMatch(value)
            : command == 'reveal' && stage == 'different-prompts'
            ? value is! String ||
                  !RegExp(r'^[a-zA-Z0-9_-]{1,48}$').hasMatch(value)
            : value != null) ||
        (command == 'send'
            ? rawSelections is! Map || rawSelections.length != 4
            : rawSelections != null) ||
        (rawSelections is Map &&
            rawSelections.entries.any(
              (entry) =>
                  entry.key is! String ||
                  !const {
                    'action',
                    'count',
                    'audience',
                    'format',
                  }.contains(entry.key) ||
                  entry.value is! String ||
                  !RegExp(r'^[a-zA-Z0-9_-]{1,48}$')
                      .hasMatch(entry.value as String),
            )) ||
        (command == 'justification'
            ? rawCriteria is! List ||
                  rawCriteria.isEmpty ||
                  rawCriteria.length > 5 ||
                  rawCriteria.any(
                    (value) =>
                        value is! String ||
                        !RegExp(r'^[a-z_-]{1,16}$').hasMatch(value),
                  )
            : rawCriteria != null) ||
        (command == 'send' &&
            (item is! String ||
                !const {
                  'PL03-party',
                  'PL03-story',
                  'PL03-space',
                }.contains(item))) ||
        (!const {'start', 'resume'}.contains(command) &&
            (item is! String ||
                !RegExp(r'^PL0[1-5]-[a-z-]{1,40}$').hasMatch(item))) ||
        (stage == 'different-prompts' &&
            command == 'reveal' &&
            !const {'a', 'b'}.contains(value)) ||
        (stage == 'different-prompts' &&
            command == 'answer' &&
            !const {'a', 'b'}.contains(value)) ||
        (stage == 'add-context' &&
            command == 'answer' &&
            !const {'0', '1', '2'}.contains(value)) ||
        (stage == 'refine-compare' &&
            command == 'justification' &&
            (rawCriteria as List).any(
              (entry) => !const {
                'action',
                'topic',
                'audience',
                'length',
                'style',
              }.contains(entry),
            ))) {
      throw const FormatException();
    }
    final body = <String, dynamic>{'command': command};
    if (item != null) body['item'] = item;
    if (value != null) body['value'] = value;
    if (rawSelections is Map) body['selections'] = rawSelections;
    if (rawCriteria is List) body['criteria'] = rawCriteria;
    final cacheKey = 'prompt-lab:$stage';
    if (!const {'start', 'resume'}.contains(command)) {
      final signature = jsonEncode(body);
      final retry = promptLabRetry[cacheKey];
      if (retry != null && retry['signature'] == signature) {
        body.addAll((retry['body'] as Map).cast<String, dynamic>());
      } else {
        body.addAll({
          'event': newEvent(),
          'revision': promptLabState[stage]?['revision'],
        });
        promptLabRetry[cacheKey] = {
          'signature': signature,
          'body': Map.of(body),
        };
      }
    }
    final response = await widget.request(
      'POST',
      'prompt-lab/v2/stations/$stage',
      body: body,
    );
    promptLabRetry.remove(cacheKey);
    promptLabState[stage] = response;
    return response;
  }

  bool cvUuid(Object? value) =>
      value is String &&
      RegExp(r'^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$').hasMatch(value);

  bool cvAsset(Object? value) =>
      value is String && RegExp(r'^[0-9a-f]{24}$').hasMatch(value);

  Future<Map<String, dynamic>> executeCV(Map<String, dynamic> message) async {
    final send = widget.cvRequest;
    final state = progress;
    final lesson = state?['lesson'] as Map?;
    final lab = lesson?['lab'];
    if (send == null ||
        state?['scene'] != 'experiment' ||
        (lab != 'training' && lab != 'comparison')) {
      throw const FormatException();
    }
    final run = message['runId'];
    final asset = message['assetId'];
    final category = message['category'];
    final op = message['op'];
    const categories = {'animals', 'fruits', 'sports-balls'};
    switch (op) {
      case 'status':
        try {
          return await send('GET', 'status');
        } on AuthApiException catch (error) {
          if (!fullJourneyPreview ||
              !const {
                'CV_STORAGE_NOT_CONFIGURED',
                'CV_DATASET_UNAVAILABLE',
              }.contains(error.code)) {
            rethrow;
          }
          return {'available': false, 'message': translate(error)};
        }
      case 'history':
        return send('GET', 'runs');
      case 'catalog' when categories.contains(category):
        return send('GET', 'catalog/$category');
      case 'image' when cvAsset(asset):
        return send('GET', 'assets/$asset/preview');
      case 'error-image' when cvUuid(run) && cvAsset(asset):
        return send('GET', 'runs/$run/errors/$asset/preview');
      case 'poll' when cvUuid(run):
        return send('GET', 'runs/$run');
      case 'result' when cvUuid(run):
        return send('GET', 'runs/$run/result');
      case 'cancel' when cvUuid(run):
        return send('POST', 'runs/$run/cancel');
      case 'train':
        final ids = message['assets'];
        final hash = message['manifest'];
        final operation = message['operationId'];
        final mode = message['mode'];
        if (!categories.contains(category) ||
            hash is! String ||
            !RegExp(r'^[0-9a-f]{64}$').hasMatch(hash) ||
            !cvUuid(operation) ||
            ids is! List ||
            ids.length < 2 ||
            ids.length > 40 ||
            !ids.every(cvAsset) ||
            !(mode == 'balanced' ||
                lab == 'comparison' && mode == 'class_balance_experiment')) {
          throw const FormatException();
        }
        return send(
          'POST',
          'runs',
          body: {
            'category_id': category,
            'dataset_id': 'lubna-interest-collections',
            'dataset_version': '2.0.0-candidate',
            'manifest_sha256': hash,
            'selected_asset_ids': ids,
            'selection_mode': mode,
            'operation_id': operation,
          },
        );
      case 'compare'
          when lab == 'comparison' &&
              cvUuid(run) &&
              cvUuid(message['alternative']):
        return send(
          'POST',
          'comparisons',
          body: {
            'v1_run_id': run,
            'v2_run_id': message['alternative'],
            'change_type': 'class_balance',
            'rationale': 'تغيير أعداد أمثلة التدريب بين الأنواع.',
          },
        );
    }
    throw const FormatException();
  }

  Future<String?> receive(String raw) async {
    if (!mounted || raw.length > 2048) return null;
    final Object? parsed;
    try {
      parsed = jsonDecode(raw);
    } on FormatException {
      return null;
    }
    if (parsed is! Map<String, dynamic> ||
        parsed['channel'] != channel ||
        parsed['version'] != protocolVersion ||
        parsed['id'] is! int) {
      return null;
    }
    final reply = {
      'type': 'response',
      'version': protocolVersion,
      'channel': channel,
      'id': parsed['id'],
    };
    final cvRead =
        parsed['action'] == 'cv' &&
        const {'image', 'error-image', 'poll'}.contains(parsed['op']);
    if (busy && !cvRead) {
      return jsonEncode({...reply, 'error': 'انتظر حفظ المحاولة الحالية.'});
    }
    if (!cvRead) busy = true;
    try {
      return jsonEncode({...reply, 'value': await execute(parsed)});
    } catch (exception) {
      return jsonEncode({...reply, 'error': translate(exception)});
    } finally {
      if (!cvRead) busy = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final html = document;
    return Scaffold(
      backgroundColor: const Color(0xfffaf8fd),
      body: html == null
          ? Center(
              child: error == null
                  ? const CircularProgressIndicator()
                  : Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(error!),
                        TextButton(
                          onPressed: load,
                          child: const Text('حاول مجددًا'),
                        ),
                        TextButton(
                          onPressed: widget.onExit,
                          child: const Text('رجوع'),
                        ),
                      ],
                    ),
            )
          : HybridPlatform(
              document: html,
              researchCamera: engagementResearch,
              researchCameraScript: hostedCameraResearch
                  ? '/v1/schools/synthetic-render/learning/t14-research/camera-host.mjs'
                  : 't14-runtime/camera-host.mjs',
              initial: jsonEncode({
                'type': 'init',
                'version': protocolVersion,
                'channel': channel,
                'value': {
                  'worlds': worlds,
                  'achievements': achievements,
                  'avatar': avatar,
                  'config': widget.avatar,
                  'reduced': MediaQuery.disableAnimationsOf(context),
                  'discoveryPreview': enableDiscovery && discoveryPreview,
                  'fullJourneyPreview': fullJourneyPreview,
                  'wardrobe': widget.onWardrobe != null,
                  'tutorPreview': tutorPreview,
                  'tutorResearchRequired': tutorResearchRequired,
                  'microAvailable': microAvailable,
                  'studentName': widget.studentName,
                  'engagementResearch': engagementResearch,
                },
              }),
              receive: receive,
            ),
    );
  }
}
