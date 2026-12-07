import 'dart:convert';
import 'dart:js_interop';

import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';
import 'package:web/web.dart' as web;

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
  web.HTMLIFrameElement? _frame;
  bool _ready = false;
  JSFunction? _statusListener;

  @override
  void initState() {
    super.initState();
    if (widget.entryMascot) {
      _statusListener = ((web.Event event) {
        final message = event as web.MessageEvent;
        if (!mounted ||
            message.source != _frame?.contentWindow ||
            message.origin != web.window.location.origin) {
          return;
        }
        final status = message.data.dartify();
        if (status == 'labna-entry-ready' ||
            status == 'labna-entry-unavailable') {
          widget.onModelStatus?.call(status == 'labna-entry-ready');
        }
      }).toJS;
      web.window.addEventListener('message', _statusListener);
    }
  }

  Future<void> _loadScene(Object element) async {
    final frame = element as web.HTMLIFrameElement;
    _frame = frame;
    _ready = false;
    frame
      ..title = 'مجسم لَبِنة التفاعلي'
      ..style.border = '0'
      ..style.width = '100%'
      ..style.height = '100%';
    if (widget.entryMascot) {
      frame
        ..tabIndex = -1
        ..style.pointerEvents = 'none';
      frame.setAttribute('aria-hidden', 'true');
    }

    final scene = await rootBundle.loadString(CompanionAssets.renderer);
    if (!mounted || _frame != frame) return;

    frame.onload = ((web.Event event) {
      _ready = true;
      _applyConfig();
    }).toJS;
    frame.srcdoc = scene.toJS;
  }

  void _applyConfig() {
    if (!_ready) return;
    _frame?.contentWindow?.postMessage(
      jsonEncode({'scene': 'steady', ...widget.config}).toJS,
      web.window.location.origin.toJS,
    );
  }

  @override
  void didUpdateWidget(covariant AvatarView oldWidget) {
    super.didUpdateWidget(oldWidget);
    _applyConfig();
  }

  @override
  void dispose() {
    _frame?.onload = null;
    if (_statusListener != null) {
      web.window.removeEventListener('message', _statusListener);
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => HtmlElementView.fromTagName(
    tagName: 'iframe',
    onElementCreated: _loadScene,
  );
}
