// ignore: deprecated_member_use
import 'package:flutter/material.dart';

enum WorldTheme {
  town('town', Color(0xffbba8f0), Color(0xff3e296f)),
  vision('vision', Color(0xff8edcf2), Color(0xff17485a)),
  library('library', Color(0xff8cdcca), Color(0xff224841)),
  detective('detective', Color(0xffffc291), Color(0xff65351e)),
  studio('studio', Color(0xffe0abe2), Color(0xff653b70));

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
        begin: Alignment.topRight,
        end: Alignment.bottomLeft,
        colors: [world.glow, world.horizon, const Color(0xfff8f2ff)],
      ),
    ),
  );
}
