import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

import 'avatar.dart';
import 'companion_assets.dart';

class EntryMascot extends StatefulWidget {
  const EntryMascot({super.key, required this.config, required this.region});

  final Map<String, dynamic> config;
  final Rect region;

  @override
  State<EntryMascot> createState() => _EntryMascotState();
}

class _EntryMascotState extends State<EntryMascot> {
  bool? modelReady;

  bool get supported =>
      kIsWeb ||
      defaultTargetPlatform == TargetPlatform.iOS ||
      defaultTargetPlatform == TargetPlatform.android ||
      defaultTargetPlatform == TargetPlatform.macOS;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Stack(
      fit: StackFit.expand,
      clipBehavior: Clip.hardEdge,
      children: [
        if (modelReady != true &&
            (!supported ||
                modelReady == false ||
                widget.config['scene'] != 'welcome-peek'))
          LayoutBuilder(
            builder: (context, bounds) => Stack(
              children: [
                Positioned(
                  left: widget.region.left * bounds.maxWidth,
                  top: widget.region.top * bounds.maxHeight,
                  width: widget.region.width * bounds.maxWidth,
                  height: widget.region.height * bounds.maxHeight,
                  child: Image.asset(
                    CompanionAssets.poster,
                    fit: BoxFit.contain,
                    filterQuality: FilterQuality.medium,
                  ),
                ),
              ],
            ),
          ),
        if (supported)
          AvatarView(
            key: const ValueKey('entry-mascot-model'),
            config: widget.config,
            entryMascot: true,
            onModelStatus: (value) {
              if (modelReady != value) setState(() => modelReady = value);
            },
          ),
      ],
    ),
  );
}
