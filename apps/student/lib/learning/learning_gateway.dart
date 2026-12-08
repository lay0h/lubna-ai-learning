import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart';

typedef LearningRequest = Future<Map<String, dynamic>> Function(
  String method,
  String path, {
  Map<String, dynamic>? body,
});

Future<Map<String, dynamic>> previewWorlds(
  String method,
  String path, {
  Map<String, dynamic>? body,
}) async {
  if (method != 'GET' || path != 'worlds') {
    throw UnsupportedError('Map preview only');
  }
  final raw = await rootBundle.loadString('assets/learning_preview.json');
  return (jsonDecode(raw) as Map).cast();
}

String newEvent() {
  final random = Random.secure();
  final bytes = List.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  final hex = bytes
      .map((value) => value.toRadixString(16).padLeft(2, '0'))
      .join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

List<Map<String, dynamic>> records(Object? value) => (value as List).cast();
