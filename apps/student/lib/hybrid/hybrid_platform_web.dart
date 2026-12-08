import 'dart:js_interop';

import 'package:flutter/widgets.dart';
import 'package:web/web.dart' as web;

class HybridPlatform extends StatefulWidget {
  const HybridPlatform({
    super.key,
    required this.document,
    required this.initial,
    required this.receive,
  });

  final String document, initial;
  final Future<String?> Function(String) receive;

  @override
  State<HybridPlatform> createState() => _HybridPlatformState();
}

class _HybridPlatformState extends State<HybridPlatform> {
  web.HTMLIFrameElement? frame;
  final bridge = web.MessageChannel();

  @override
  void initState() {
    super.initState();
    bridge.port1.onmessage = ((web.MessageEvent event) {
      final data = event.data;
      if (data == null || !data.isA<JSString>()) {
        return;
      }
      widget.receive((data as JSString).toDart).then((reply) {
        if (mounted && reply != null) bridge.port1.postMessage(reply.toJS);
      });
    }).toJS;
  }

  @override
  void dispose() {
    bridge.port1.close();
    frame?.onload = null;
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => HtmlElementView.fromTagName(
    tagName: 'iframe',
    onElementCreated: (Object element) {
      final iframe = element as web.HTMLIFrameElement;
      frame = iframe;
      iframe
        ..setAttribute('sandbox', 'allow-scripts')
        ..title = 'رحلة لَبِنة'
        ..style.border = '0'
        ..style.width = '100%'
        ..style.height = '100%'
        ..onload = ((web.Event _) {
          iframe.onload = null;
          iframe.contentWindow?.postMessage(
            widget.initial.toJS,
            '*'.toJS,
            <JSObject>[bridge.port2].toJS,
          );
        }).toJS
        ..srcdoc = widget.document.toJS;
    },
  );
}
