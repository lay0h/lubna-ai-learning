import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

import 'avatar.dart';
import 'companion_assets.dart';

class EntryMascot extends StatefulWidget {
  const EntryMascot({
    super.key,
    required this.config,
    required this.region,
    this.onStatus,
  });

  final Map<String, dynamic> config;
  final Rect region;
  final ValueChanged<bool>? onStatus;

  @override
  State<EntryMascot> createState() => _EntryMascotState();
}

class _EntryMascotState extends State<EntryMascot> {
  bool ready = false;

  bool get supported =>
      kIsWeb ||
      defaultTargetPlatform == TargetPlatform.iOS ||
      defaultTargetPlatform == TargetPlatform.android ||
      defaultTargetPlatform == TargetPlatform.macOS;

  @override
  void initState() {
    super.initState();
    if (!supported) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) widget.onStatus?.call(false);
      });
    }
  }

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Stack(
      fit: StackFit.expand,
      clipBehavior: Clip.hardEdge,
      children: [
        if (!ready)
          LayoutBuilder(
            builder: (context, bounds) => Stack(
              children: [
                Positioned(
                  left: widget.region.left * bounds.maxWidth,
                  top: widget.region.top * bounds.maxHeight,
                  width: widget.region.width * bounds.maxWidth,
                  height: widget.region.height * bounds.maxHeight,
                  child: Transform.scale(
                    scale: widget.config['scene'] == 'intro' ? 1.85 : 1,
                    alignment: const Alignment(0, -.46),
                    child: Image.asset(
                      CompanionAssets.poster,
                      fit: BoxFit.contain,
                      filterQuality: FilterQuality.medium,
                    ),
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
              if (ready != value) setState(() => ready = value);
              widget.onStatus?.call(value);
            },
          ),
      ],
    ),
  );
}
