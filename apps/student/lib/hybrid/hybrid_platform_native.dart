import 'dart:convert';

import 'package:flutter/widgets.dart';
import 'package:webview_flutter/webview_flutter.dart';

class HybridPlatform extends StatefulWidget {
  const HybridPlatform({
    super.key,
    required this.document,
    required this.initial,
    required this.receive,
    this.researchCamera = false,
    this.researchCameraScript = 't14-runtime/camera-host.mjs',
  });

  final String document, initial;
  final Future<String?> Function(String) receive;
  final bool researchCamera;
  final String researchCameraScript;

  @override
  State<HybridPlatform> createState() => _HybridPlatformState();
}

class _HybridPlatformState extends State<HybridPlatform> {
  late final WebViewController controller;

  @override
  void initState() {
    super.initState();
    final document = jsonEncode(widget.document).replaceAll('<', r'\u003c');
    final initial = jsonEncode(widget.initial).replaceAll('<', r'\u003c');
    controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..addJavaScriptChannel(
        'LabnaBridge',
        onMessageReceived: (message) async {
          final reply = await widget.receive(message.message);
          if (mounted && reply != null) {
            await controller.runJavaScript(
              'sendToExperience(${jsonEncode(reply)})',
            );
          }
        },
      )
      ..setNavigationDelegate(
        NavigationDelegate(
          onNavigationRequest: (request) =>
              const {'about:blank', 'about:srcdoc'}.contains(request.url)
              ? NavigationDecision.navigate
              : NavigationDecision.prevent,
        ),
      )
      ..loadHtmlString('''
<!doctype html><html lang="ar"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-src about:">
<style>html,body,iframe{margin:0;border:0;width:100%;height:100%;display:block;background:#faf8fd}</style>
<iframe id="experience" title="رحلة لَبِنة" sandbox="allow-scripts"></iframe>
<script>
const frame = document.getElementById('experience');
const bridge = new MessageChannel();
function sendToExperience(value) { bridge.port1.postMessage(value); }
bridge.port1.onmessage = event => {
  if (typeof event.data === 'string') LabnaBridge.postMessage(event.data);
};
frame.onload = () => {
  frame.onload = null;
  frame.contentWindow.postMessage($initial, '*', [bridge.port2]);
};
frame.srcdoc = $document;
</script></html>
''');
  }

  @override
  Widget build(BuildContext context) => WebViewWidget(controller: controller);
}
