import 'dart:convert';
import 'dart:js_interop';

import 'package:flutter/widgets.dart';
import 'package:flutter/services.dart';
import 'package:web/web.dart' as web;

class AvatarView extends StatefulWidget {
  const AvatarView({super.key, required this.config});

  final Map<String, dynamic> config;

  @override
  State<AvatarView> createState() => _AvatarViewState();
}

class _AvatarViewState extends State<AvatarView> {
  web.HTMLIFrameElement? _frame;
  bool _ready = false;

  Future<void> _loadScene(Object element) async {
    final frame = element as web.HTMLIFrameElement;
    _frame = frame;
    _ready = false;
    frame
      ..title = 'مجسم لَبِنة التفاعلي'
      ..style.border = '0'
      ..style.width = '100%'
      ..style.height = '100%';

    final scene = await rootBundle.loadString('assets/avatar.html');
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
      jsonEncode(widget.config).toJS,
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
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => HtmlElementView.fromTagName(
    tagName: 'iframe',
    onElementCreated: _loadScene,
  );
}
