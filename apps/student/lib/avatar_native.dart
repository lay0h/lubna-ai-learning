import 'dart:convert';

import 'package:flutter/widgets.dart';
import 'package:webview_flutter/webview_flutter.dart';

class AvatarView extends StatefulWidget {
  const AvatarView({super.key, required this.config});
  final Map<String, dynamic> config;
  @override
  State<AvatarView> createState() => _AvatarViewState();
}

class _AvatarViewState extends State<AvatarView> {
  late final WebViewController controller;
  bool ready = false;
  @override
  void initState() {
    super.initState();
    controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0x00000000))
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) {
            ready = true;
            update();
          },
        ),
      )
      ..loadFlutterAsset('assets/avatar.html');
  }

  void update() {
    if (ready) {
      controller.runJavaScript(
        'window.applyConfig(${jsonEncode(widget.config)})',
      );
    }
  }

  @override
  void didUpdateWidget(covariant AvatarView oldWidget) {
    super.didUpdateWidget(oldWidget);
    update();
  }

  @override
  Widget build(BuildContext context) => WebViewWidget(controller: controller);
}
