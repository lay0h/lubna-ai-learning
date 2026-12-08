// ignore: deprecated_member_use
import 'package:flutter/material.dart';

enum WorldTheme {
  town('town', Color(0xff7fe0cf), Color(0xff24304f)),
  vision('vision', Color(0xffa9e4ff), Color(0xff24304f)),
  library('library', Color(0xffd1c4ff), Color(0xff24304f)),
  detective('detective', Color(0xffffc6ae), Color(0xff24304f)),
  studio('studio', Color(0xffffe27a), Color(0xff24304f));

  const WorldTheme(this.assetKey, this.glow, this.ink);
  final String assetKey;
  final Color glow, ink;
  Color get horizon => Color.lerp(glow, Colors.white, .45)!;
  String get island => 'assets/worlds/$assetKey.webp';
  String get roadmapProps => 'assets/worlds/props-$assetKey.webp';

  static WorldTheme forId(String id) => switch (id) {
    'visual_intelligence' => vision,
    'language_lab' => library,
    'ai_detective' => detective,
    'prompt_lab' => studio,
    _ => town,
  };
}

class RoadmapBackdrop extends StatelessWidget {
  const RoadmapBackdrop(this.world, {super.key});
  final WorldTheme world;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [world.glow, world.horizon, const Color(0xffd6f5e6)],
      ),
    ),
  );
}
