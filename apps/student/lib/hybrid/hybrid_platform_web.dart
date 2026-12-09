import 'dart:convert';
import 'dart:js_interop';

import 'package:flutter/widgets.dart';
import 'package:web/web.dart' as web;

@JS('labnaCreateResearchCamera')
external ResearchCamera createResearchCamera(JSFunction notify);

extension type ResearchCamera(JSObject _) implements JSObject {
  external void enable();
  external void pause();
  external void resume();
  external void stop();
  external void dispose();
}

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
  web.HTMLIFrameElement? frame;
  final bridge = web.MessageChannel();
  ResearchCamera? camera;
  web.HTMLScriptElement? cameraScript;
  bool cameraRequested = false;
  bool cameraForeground = false;
  bool cameraConsentSent = false;
  late final Map<String, dynamic> protocol = jsonDecode(widget.initial);

  void cameraEvent(String event) {
    if (!mounted || !cameraRequested) return;
    bridge.port1.postMessage(
      jsonEncode({
        'type': 'engagement-camera-state',
        'channel': protocol['channel'],
        'version': protocol['version'],
        'event': event,
      }).toJS,
    );
    if (const {'permission-denied', 'unavailable', 'revoked'}.contains(event)) {
      cameraRequested = false;
      cameraForeground = false;
      cameraConsentSent = false;
    }
  }

  void startCamera() {
    final host = camera;
    if (host == null) return;
    if (cameraConsentSent) {
      host.resume();
    } else {
      cameraConsentSent = true;
      host.enable();
    }
  }

  bool handleCamera(String raw) {
    if (!widget.researchCamera || raw.length > 256) return false;
    final Object? message;
    try {
      message = jsonDecode(raw);
    } on FormatException {
      return false;
    }
    if (message is! Map || message['type'] != 'engagement-camera') return false;
    if (message.length != 4 ||
        message['channel'] != protocol['channel'] ||
        message['version'] != protocol['version']) {
      return true;
    }
    switch (message['action']) {
      case 'enable':
        if (cameraRequested) break;
        cameraRequested = true;
        cameraForeground = true;
        if (camera != null) {
          startCamera();
        } else if (cameraScript == null) {
          final script = web.HTMLScriptElement()
            ..type = 'module'
            ..src = widget.researchCameraScript;
          cameraScript = script;
          script.onload = ((web.Event _) {
            if (!mounted) return;
            try {
              camera = createResearchCamera(
                ((JSString value) {
                  cameraEvent(value.toDart);
                }).toJS,
              );
              if (cameraRequested && cameraForeground) startCamera();
            } catch (_) {
              cameraEvent('unavailable');
            }
          }).toJS;
          script.onerror = ((web.Event _) {
            cameraScript = null;
            script.remove();
            cameraEvent('unavailable');
          }).toJS;
          web.document.head?.append(script);
        }
      case 'pause':
        cameraForeground = false;
        camera?.pause();
      case 'resume':
        if (!cameraRequested || cameraForeground) break;
        cameraForeground = true;
        startCamera();
      case 'stop':
        cameraRequested = false;
        cameraForeground = false;
        cameraConsentSent = false;
        camera?.stop();
    }
    return true;
  }

  @override
  void initState() {
    super.initState();
    bridge.port1.onmessage = ((web.MessageEvent event) {
      final data = event.data;
      if (data == null || !data.isA<JSString>()) {
        return;
      }
      final raw = (data as JSString).toDart;
      if (handleCamera(raw)) return;
      widget.receive(raw).then((reply) {
        if (mounted && reply != null) bridge.port1.postMessage(reply.toJS);
      });
    }).toJS;
  }

  @override
  void dispose() {
    cameraRequested = false;
    camera?.dispose();
    cameraScript?.remove();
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
