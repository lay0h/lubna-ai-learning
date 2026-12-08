import 'dart:convert';

import 'package:flutter/services.dart';

abstract final class CompanionAssets {
  static const renderer = 'assets/entry_mascot.html';
  static const model = 'assets/companion.glb';
  static const accessories = 'assets/companion_accessories.glb';
  static const poster = 'assets/entry_mascot_poster.png';

  static Future<String> encodeAsset(String asset) async {
    final bytes = await rootBundle.load(asset);
    return base64Encode(
      bytes.buffer.asUint8List(bytes.offsetInBytes, bytes.lengthInBytes),
    );
  }

  // The learning journey's opaque iframe has no network access.
  static Future<String> loadSandboxDocument() async {
    final [html, mesh, props, image] = await Future.wait([
      rootBundle.loadString(renderer),
      encodeAsset(model),
      encodeAsset(accessories),
      encodeAsset(poster),
    ]);
    final arguments = jsonEncode([mesh, props, 'data:image/png;base64,$image']);
    return html
        .replaceFirst(
          'data-companion-mode="asset"',
          'data-companion-mode="bundled"',
        )
        .replaceFirst(
          '<!-- bundled-companion -->',
          '<script>window.installBundledCompanion(...$arguments);</script>',
        );
  }
}
