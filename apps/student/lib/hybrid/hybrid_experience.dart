import 'dart:async';
import 'dart:convert';

// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../auth.dart';
import '../learning/learning_gateway.dart';
import 'hybrid_platform.dart';

class HybridExperience extends StatefulWidget {
  const HybridExperience({
    super.key,
    required this.request,
    this.cvRequest,
    required this.avatar,
    required this.onExit,
    required this.onSessionRejected,
  });

  final LearningRequest request;
  final LearningRequest? cvRequest;
  final Map<String, dynamic> avatar;
  final VoidCallback onExit, onSessionRejected;

  @override
  State<HybridExperience> createState() => _HybridExperienceState();
}

class _HybridExperienceState extends State<HybridExperience> {
  final channel = newEvent();
  String? document, avatar, error;
  List<dynamic>? worlds;
  Map<String, dynamic>? progress;
  Map<String, dynamic>? pending;
  Map<String, dynamic>? microPending;
  String? microActive;
  bool busy = false;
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
        rootBundle.loadString('assets/avatar.html'),
      ]);
      final data = await widget.request('GET', 'worlds');
      if (mounted) {
        setState(() {
          document = assets[0];
          avatar = assets[1];
          worlds = data['worlds'] as List;
        });
      }
    } catch (exception) {
      if (mounted) setState(() => error = translate(exception));
    }
  }

  String translate(Object exception) {
    if (exception is AuthApiException) {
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
      if (exception.code == 'REFLECTION_ALREADY_SAVED') {
        return 'وصلت فكرتك للُبنى من قبل.';
      }
      if (const {'PROGRESS_CHANGED', 'CHALLENGE_CHANGED'}.contains(exception.code)) {
        return 'تغيّر تقدّمك. أعد فتح التحدي ثم حاول مجددًا.';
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
    })
      key: value[key],
  };

  bool playable(String key) => (worlds ?? []).any(
    (world) => (world['lessons'] as List).any(
      (node) => node['id'] == key && node['playable'] == true,
    ),
  );

  Future<Object?> micro(Map<String, dynamic> message) async {
    final action = message['action'];
    if (action == 'micro-next') {
      final skill = message['skill'];
      final after = message['after'];
      final interest = message['interest'];
      if (skill is! String ||
          !RegExp(r'^(DA-01|VI-02|t13-[a-z-]{1,40})$').hasMatch(skill) ||
          (after != null && after != microActive) ||
          (interest != null && interest != 'gaming' && interest != 'football')) {
        throw const FormatException();
      }
      final served = await widget.request('POST', 'micro/skills/$skill/next', body: {
        if (after != null) 'after': after,
        'practice': message['practice'] == true,
        if (interest != null) 'interest': interest,
      });
      if (served['id'] is String) {
        microActive = served['id'] as String;
        microPending = null;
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
        if (answers is! Map || answers.isEmpty || answers.length > 3) {
          throw const FormatException();
        }
        bool option(Object? value) =>
            value is String && RegExp(r'^[a-z0-9]{1,8}$').hasMatch(value);
        for (final value in answers.entries) {
          if (!option(value.key) ||
              !(option(value.value) ||
                  value.value is List &&
                      (value.value as List).length <= 3 &&
                      (value.value as List).every(option))) {
            throw const FormatException();
          }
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
    final retry = microPending;
    final event = retry != null && retry['operation'] == operation
        ? retry['event'] as String
        : newEvent();
    microPending = {'operation': operation, 'event': event};
    final response = await widget.request(
      'POST', 'micro/assignments/$id/$path',
      body: {'event': event, ...fields},
    );
    microPending = null;
    return response;
  }

  Future<Object?> execute(Map<String, dynamic> message) async {
    final action = message['action'];
    switch (action) {
      case 'cv-catalog':
        final category = message['category'];
        if (widget.cvRequest == null ||
            category is! String ||
            !const {'animals', 'fruits', 'sports-balls'}.contains(category)) {
          throw const FormatException();
        }
        return widget.cvRequest!('GET', 'catalog/$category');
      case 'cv-start':
        final payload = message['payload'];
        if (widget.cvRequest == null ||
            payload is! Map ||
            payload.length != 5 ||
            payload['dataset_id'] != 'lubna-interest-collections' ||
            payload['dataset_version'] != '2.0.0-candidate' ||
            payload['manifest_sha256'] is! String ||
            payload['category_id'] is! String ||
            payload['selected_asset_ids'] is! List) {
          throw const FormatException();
        }
        return widget.cvRequest!(
          'POST',
          'runs',
          body: Map<String, dynamic>.from(payload),
        );
      case 'cv-poll':
      case 'cv-cancel':
      case 'cv-result':
        final runId = message['runId'];
        if (widget.cvRequest == null ||
            runId is! String ||
            !RegExp(r'^[0-9a-fA-F-]{8}-[0-9a-fA-F-]{4}-[0-9a-fA-F-]{4}-[0-9a-fA-F-]{4}-[0-9a-fA-F-]{12}$').hasMatch(runId)) {
          throw const FormatException();
        }
        final suffix = switch (action) {
          'cv-cancel' => '/cancel',
          'cv-result' => '/result',
          _ => '',
        };
        return widget.cvRequest!(
          action == 'cv-cancel' ? 'POST' : 'GET',
          'runs/$runId$suffix',
        );
      case 'micro-attempt':
      case 'micro-hint':
      case 'micro-reflection':
        return micro(message);
      case 'worlds':
        return worlds =
            (await widget.request('GET', 'worlds'))['worlds'] as List;
      case 'close':
        progress = null;
        pending = null;
        microActive = null;
        microPending = null;
        return null;
      case 'exit':
        widget.onExit();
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
        if (scene is! String ||
            !(lesson['scenes'] as List).any((entry) => entry['id'] == scene)) {
          throw const FormatException();
        }
        final next = await widget.request(
          'PATCH',
          '$resource/checkpoint',
          body: {'revision': state['revision'], 'scene': scene},
        );
        progress = next;
        pending = null;
        return publicProgress(next);
      case 'hint':
      case 'answer':
        final lesson = state['lesson'] as Map;
        final item = message['item'];
        final choice = message['choice'];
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
    if (busy) {
      return jsonEncode({...reply, 'error': 'انتظر حفظ المحاولة الحالية.'});
    }
    busy = true;
    try {
      return jsonEncode({...reply, 'value': await execute(parsed)});
    } catch (exception) {
      return jsonEncode({...reply, 'error': translate(exception)});
    } finally {
      busy = false;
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
              initial: jsonEncode({
                'type': 'init',
                'version': protocolVersion,
                'channel': channel,
                'value': {
                  'worlds': worlds,
                  'avatar': avatar,
                  'config': widget.avatar,
                  'reduced': MediaQuery.disableAnimationsOf(context),
                },
              }),
              receive: receive,
            ),
    );
  }
}
).hasMatch(runId)) {
          throw const FormatException();
        }
        final suffix = switch (action) {
          'cv-cancel' => '/cancel',
          'cv-result' => '/result',
          _ => '',
        };
        return widget.cvRequest!(
          action == 'cv-cancel' ? 'POST' : 'GET',
          'runs/$runId$suffix',
        );
      case 'micro-next':
      case 'micro-attempt':
      case 'micro-hint':
      case 'micro-reflection':
        return micro(message);
      case 'worlds':
        return worlds =
            (await widget.request('GET', 'worlds'))['worlds'] as List;
      case 'close':
        progress = null;
        pending = null;
        microActive = null;
        microPending = null;
        return null;
      case 'exit':
        widget.onExit();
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
        if (scene is! String ||
            !(lesson['scenes'] as List).any((entry) => entry['id'] == scene)) {
          throw const FormatException();
        }
        final next = await widget.request(
          'PATCH',
          '$resource/checkpoint',
          body: {'revision': state['revision'], 'scene': scene},
        );
        progress = next;
        pending = null;
        return publicProgress(next);
      case 'hint':
      case 'answer':
        final lesson = state['lesson'] as Map;
        final item = message['item'];
        final choice = message['choice'];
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
    if (busy) {
      return jsonEncode({...reply, 'error': 'انتظر حفظ المحاولة الحالية.'});
    }
    busy = true;
    try {
      return jsonEncode({...reply, 'value': await execute(parsed)});
    } catch (exception) {
      return jsonEncode({...reply, 'error': translate(exception)});
    } finally {
      busy = false;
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
              initial: jsonEncode({
                'type': 'init',
                'version': protocolVersion,
                'channel': channel,
                'value': {
                  'worlds': worlds,
                  'avatar': avatar,
                  'config': widget.avatar,
                  'reduced': MediaQuery.disableAnimationsOf(context),
                },
              }),
              receive: receive,
            ),
    );
  }
}
).hasMatch(runId)) {
          throw const FormatException();
        }
        final suffix = switch (action) {
          'cv-cancel' => '/cancel',
          'cv-result' => '/result',
          _ => '',
        };
        return widget.cvRequest!(
          action == 'cv-cancel' ? 'POST' : 'GET',
          'runs/$runId$suffix',
        );
      case 'micro-attempt':
      case 'micro-hint':
      case 'micro-reflection':
        return micro(message);
      case 'worlds':
        return worlds =
            (await widget.request('GET', 'worlds'))['worlds'] as List;
      case 'close':
        progress = null;
        pending = null;
        microActive = null;
        microPending = null;
        return null;
      case 'exit':
        widget.onExit();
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
        if (scene is! String ||
            !(lesson['scenes'] as List).any((entry) => entry['id'] == scene)) {
          throw const FormatException();
        }
        final next = await widget.request(
          'PATCH',
          '$resource/checkpoint',
          body: {'revision': state['revision'], 'scene': scene},
        );
        progress = next;
        pending = null;
        return publicProgress(next);
      case 'hint':
      case 'answer':
        final lesson = state['lesson'] as Map;
        final item = message['item'];
        final choice = message['choice'];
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
    if (busy) {
      return jsonEncode({...reply, 'error': 'انتظر حفظ المحاولة الحالية.'});
    }
    busy = true;
    try {
      return jsonEncode({...reply, 'value': await execute(parsed)});
    } catch (exception) {
      return jsonEncode({...reply, 'error': translate(exception)});
    } finally {
      busy = false;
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
              initial: jsonEncode({
                'type': 'init',
                'version': protocolVersion,
                'channel': channel,
                'value': {
                  'worlds': worlds,
                  'avatar': avatar,
                  'config': widget.avatar,
                  'reduced': MediaQuery.disableAnimationsOf(context),
                },
              }),
              receive: receive,
            ),
    );
  }
}
).hasMatch(runId)) {
          throw const FormatException();
        }
        final suffix = switch (action) {
          'cv-cancel' => '/cancel',
          'cv-result' => '/result',
          _ => '',
        };
        return widget.cvRequest!(
          action == 'cv-cancel' ? 'POST' : 'GET',
          'runs/$runId$suffix',
        );
      case 'micro-next':
      case 'micro-attempt':
      case 'micro-hint':
      case 'micro-reflection':
        return micro(message);
      case 'worlds':
        return worlds =
            (await widget.request('GET', 'worlds'))['worlds'] as List;
      case 'close':
        progress = null;
        pending = null;
        microActive = null;
        microPending = null;
        return null;
      case 'exit':
        widget.onExit();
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
        if (scene is! String ||
            !(lesson['scenes'] as List).any((entry) => entry['id'] == scene)) {
          throw const FormatException();
        }
        final next = await widget.request(
          'PATCH',
          '$resource/checkpoint',
          body: {'revision': state['revision'], 'scene': scene},
        );
        progress = next;
        pending = null;
        return publicProgress(next);
      case 'hint':
      case 'answer':
        final lesson = state['lesson'] as Map;
        final item = message['item'];
        final choice = message['choice'];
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
    if (busy) {
      return jsonEncode({...reply, 'error': 'انتظر حفظ المحاولة الحالية.'});
    }
    busy = true;
    try {
      return jsonEncode({...reply, 'value': await execute(parsed)});
    } catch (exception) {
      return jsonEncode({...reply, 'error': translate(exception)});
    } finally {
      busy = false;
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
              initial: jsonEncode({
                'type': 'init',
                'version': protocolVersion,
                'channel': channel,
                'value': {
                  'worlds': worlds,
                  'avatar': avatar,
                  'config': widget.avatar,
                  'reduced': MediaQuery.disableAnimationsOf(context),
                },
              }),
              receive: receive,
            ),
    );
  }
}
