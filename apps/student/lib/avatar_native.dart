import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:webview_flutter/webview_flutter.dart';

import 'companion_assets.dart';

class AvatarView extends StatefulWidget {
  const AvatarView({
    super.key,
    required this.config,
    this.entryMascot = false,
    this.onModelStatus,
  });
  final Map<String, dynamic> config;
  final bool entryMascot;
  final ValueChanged<bool>? onModelStatus;
  @override
  State<AvatarView> createState() => _AvatarViewState();
}

class _AvatarViewState extends State<AvatarView> {
  late final WebViewController controller;
  bool ready = false;
  bool _loadingModel = false;
  @override
  void initState() {
    super.initState();
    controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0x00000000))
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) {
            if (!mounted) return;
            ready = true;
            update();
            unawaited(_sendEntryModel());
          },
        ),
      );
    controller.addJavaScriptChannel(
      'EntryMascotStatus',
      onMessageReceived: (message) {
        if (mounted) widget.onModelStatus?.call(message.message == 'ready');
      },
    );
    controller.loadFlutterAsset(CompanionAssets.renderer);
  }

  Future<void> _sendEntryModel() async {
    if (_loadingModel) return;
    _loadingModel = true;
    try {
      final asset = await rootBundle.load(CompanionAssets.model);
      final accessories = await CompanionAssets.encodeAsset(
        CompanionAssets.accessories,
      );
      if (!mounted) return;
      await controller.runJavaScript(
        'window.setCompanionAccessories(${jsonEncode(accessories)})',
      );
      final bytes = asset.buffer.asUint8List(
        asset.offsetInBytes,
        asset.lengthInBytes,
      );
      await controller.runJavaScript('window.beginEntryModel(${bytes.length})');
      const chunkSize = 768 * 1024;
      for (
        var offset = 0;
        offset < bytes.length && mounted;
        offset += chunkSize
      ) {
        final count = (bytes.length - offset).clamp(0, chunkSize);
        final chunk = base64Encode(
          bytes.buffer.asUint8List(bytes.offsetInBytes + offset, count),
        );
        await controller.runJavaScript(
          "window.appendEntryModel($offset,'$chunk')",
        );
      }
      if (mounted) await controller.runJavaScript('window.finishEntryModel()');
    } catch (_) {
      if (mounted) widget.onModelStatus?.call(false);
    }
  }

  void update() {
    if (ready) {
      controller.runJavaScript(
        'window.applyConfig(${jsonEncode({'scene': 'steady', ...widget.config})})',
      );
    }
  }

  @override
  void didUpdateWidget(covariant AvatarView oldWidget) {
    super.didUpdateWidget(oldWidget);
    update();
  }

  @override
  Widget build(BuildContext context) {
    final view = WebViewWidget(controller: controller);
    return widget.entryMascot ? IgnorePointer(child: view) : view;
  }
}
