import 'package:flutter/foundation.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'device_preview.dart';
import 'entry_mascot.dart';
import 'learning/learning_experience.dart';
import 'learning/learning_gateway.dart';

void main() {
  if (!kDebugMode) throw UnsupportedError('Learning preview is debug-only.');
  runApp(
    DevicePreview(
      app: const _LearningPreview(),
      startWithPhone: Uri.base.queryParameters['device'] == 'phone',
      startLandscape: Uri.base.queryParameters['orientation'] == 'landscape',
    ),
  );
}

class _LearningPreview extends StatelessWidget {
  const _LearningPreview();

  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    locale: const Locale('ar'),
    supportedLocales: const [Locale('ar')],
    // ignore: deprecated_member_use
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff6453b4)),
    ),
    home: LearningExperience(
      request: previewWorlds,
      initialWorld: Uri.base.queryParameters['world'],
      avatar: EntryMascot(
        region: const Rect.fromLTWH(0, 0, 1, 1),
        config: {
          'body': '#ffffff',
          'light': '#ffc9a0',
          'eye': '#a6e1ce',
          'visor': '#252039',
          'accessories': ['flower'],
          'scene': 'steady',
          'reducedMotion': MediaQuery.disableAnimationsOf(context),
        },
      ),
      onExit: _noop,
      onSessionRejected: _noop,
    ),
  );
}

void _noop() {}
