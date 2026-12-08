// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import '../entry_theme.dart';
import 'learning_gateway.dart';
import 'world_theme.dart';

class WorldHub extends StatefulWidget {
  const WorldHub({
    super.key,
    required this.worlds,
    required this.focused,
    required this.avatar,
    required this.onOpen,
  });

  final List<Map<String, dynamic>> worlds;
  final int focused;
  final Widget avatar;
  final ValueChanged<int> onOpen;

  @override
  State<WorldHub> createState() => _WorldHubState();
}

class _WorldHubState extends State<WorldHub>
    with SingleTickerProviderStateMixin {
  static const stops = [
    Offset(.25, .80),
    Offset(.75, .71),
    Offset(.76, .43),
    Offset(.24, .39),
    Offset(.50, .20),
  ];
  static const companionHome = Offset(.49, .56);
  late final travel = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 470),
  );
  int? destination;

  @override
  void dispose() {
    travel.dispose();
    super.dispose();
  }

  Future<void> open(int index) async {
    if (destination != null) return;
    final world = widget.worlds[index];
    if (world['state'] == 'locked') {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            world['reason'] == 'TEACHER_APPROVAL_REQUIRED'
                ? 'ينتظر هذا العالم موافقة المعلّم.'
                : 'أكمل المتطلبات السابقة لفتح هذا العالم.',
          ),
        ),
      );
      return;
    }
    if (MediaQuery.disableAnimationsOf(context)) {
      widget.onOpen(index);
      return;
    }
    setState(() => destination = index);
    try {
      await travel.forward().orCancel;
    } on TickerCanceled {
      return;
    }
    if (mounted) widget.onOpen(index);
  }

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, bounds) {
      final reduced = MediaQuery.disableAnimationsOf(context);
      final compact = bounds.maxHeight < 490;
      final height = bounds.maxHeight.clamp(
        compact ? 326.0 : 480.0,
        double.infinity,
      );
      final width = bounds.maxWidth.clamp(
        0.0,
        height * (compact ? 1.72 : 1.12),
      );
      final visual = (width * .47).clamp(0.0, height * .30);
      final robot = (visual * .60).clamp(55.0, 154.0);
      final focused = destination ?? widget.focused;
      Offset point(Offset fraction) =>
          Offset(fraction.dx * width, fraction.dy * height);
      return EntryBackdrop(
        palette: const EntryTheme(false),
        scene: EntryScene.map,
        child: SingleChildScrollView(
          child: Center(
            child: SizedBox(
              width: width,
              height: height,
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Positioned.fill(
                    child: CustomPaint(painter: _HubRoute(stops, focused)),
                  ),
                  for (final (index, world) in widget.worlds.indexed)
                    Positioned(
                      left: point(stops[index]).dx - visual / 2,
                      top: (point(stops[index]).dy - visual * .72).clamp(
                        0,
                        height,
                      ),
                      width: visual,
                      child: _WorldStop(
                        world: world,
                        active: index == focused,
                        number: index + 1,
                        reduced: reduced,
                        imageSize: visual,
                        onTap: world['access'] != null && world['access'] != 'open'
                            ? null
                            : () => open(index),
                      ),
                    ),
                  AnimatedBuilder(
                    animation: travel,
                    child: IgnorePointer(
                      child: ExcludeSemantics(
                        child: TweenAnimationBuilder<double>(
                          key: ValueKey(reduced),
                          tween: Tween(begin: reduced ? 0 : -12, end: 0),
                          duration: reduced
                              ? Duration.zero
                              : const Duration(milliseconds: 700),
                          curve: Curves.easeOutBack,
                          builder: (context, lift, child) =>
                              Transform.translate(
                                offset: Offset(0, lift),
                                child: child,
                              ),
                          child: widget.avatar,
                        ),
                      ),
                    ),
                    builder: (context, child) {
                      final target = destination == null
                          ? companionHome
                          : stops[destination!];
                      final here = point(
                        Offset.lerp(
                          companionHome,
                          target,
                          Curves.easeInOutCubic.transform(travel.value),
                        )!,
                      );
                      return Positioned(
                        left: here.dx - robot / 2,
                        top: here.dy - robot * .70,
                        width: robot,
                        height: robot,
                        child: child!,
                      );
                    },
                  ),
                ],
              ),
            ),
          ),
        ),
      );
    },
  );
}

class _WorldStop extends StatelessWidget {
  const _WorldStop({
    required this.world,
    required this.active,
    required this.number,
    required this.reduced,
    required this.imageSize,
    required this.onTap,
  });
  final Map<String, dynamic> world;
  final bool active, reduced;
  final int number;
  final double imageSize;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final nodes = records(world['lessons']);
    final completed = nodes.where((n) => n['state'] == 'completed').length;
    final count = nodes
        .where(
          (n) => ['available', 'current', 'completed'].contains(n['state']),
        )
        .length;
    final lockLabel = switch (world['access']) {
      'pending' => 'بانتظار موافقة المعلم',
      'rejected' => 'لم يوافق المعلم',
      'unavailable' => 'الموافقة غير متاحة الآن',
      _ => null,
    };
    final state = lockLabel ?? (world['state'] == 'locked'
        ? 'مقفل'
        : completed == nodes.length
        ? 'مكتمل'
        : count == 0
        ? 'قيد الإعداد'
        : completed > 0
        ? '$completed من $count'
        : nodes.any((n) => n['state'] == 'current')
        ? 'قيد التقدّم'
        : 'متاح');
    final theme = WorldTheme.forId(world['id'] as String);
    final duration = reduced
        ? Duration.zero
        : const Duration(milliseconds: 290);
    final badge = switch (state) {
      _ when world['state'] == 'locked' => Icons.lock_rounded,
      'مكتمل' => Icons.check_rounded,
      'قيد التقدّم' => Icons.flag_rounded,
      _ => null,
    };
    return Directionality(
      textDirection: TextDirection.rtl,
      child: Semantics(
        label: "${world['title']}، $state",
        button: true,
        enabled: onTap != null,
        selected: active,
        onTap: onTap,
        child: ExcludeSemantics(
          child: Material(
            color: Colors.transparent,
            child: InkWell(
              borderRadius: BorderRadius.circular(30),
              onTap: onTap,
              child: AnimatedScale(
                duration: duration,
                scale: active && !reduced ? 1.05 : 1,
                child: Column(
                  children: [
                    SizedBox(
                      height: imageSize * .87,
                      child: Stack(
                        alignment: Alignment.bottomCenter,
                        children: [
                          Positioned(
                            bottom: imageSize * .05,
                            left: imageSize * .10,
                            right: imageSize * .10,
                            child: AnimatedContainer(
                              duration: duration,
                              height: imageSize * .14,
                              decoration: BoxDecoration(
                                borderRadius: BorderRadius.circular(150),
                                gradient: RadialGradient(
                                  colors: [
                                    active
                                        ? const Color(0xb6fff4b9)
                                        : const Color(0x6658e3f5),
                                    const Color(0x0058e3f5),
                                  ],
                                ),
                              ),
                            ),
                          ),
                          Padding(
                            padding: EdgeInsets.only(bottom: imageSize * .07),
                            child: Image.asset(
                              theme.island,
                              fit: BoxFit.contain,
                              opacity: AlwaysStoppedAnimation(
                                world['state'] == 'locked' ? .68 : 1,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    DecoratedBox(
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(16),
                        color: active
                            ? const Color(0xffffe5a9)
                            : const Color(0xff574b81),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 9,
                          vertical: 2,
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (badge != null) ...[
                              Icon(
                                badge,
                                size: 13,
                                color: active
                                    ? const Color(0xff382944)
                                    : Colors.white,
                              ),
                              const SizedBox(width: 4),
                            ],
                            Text(
                              '$number',
                              style: TextStyle(
                                color: active
                                    ? const Color(0xff382944)
                                    : Colors.white,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 4),
                    DecoratedBox(
                      decoration: BoxDecoration(
                        color: const Color(0xedf6f2ff),
                        borderRadius: BorderRadius.circular(16),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              world['title'] as String,
                              textAlign: TextAlign.center,
                              style: const TextStyle(
                                color: Color(0xff292647),
                                fontSize: 15,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            Text(
                              state,
                              textAlign: TextAlign.center,
                              style: const TextStyle(
                                color: Color(0xff514872),
                                fontSize: 11,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _HubRoute extends CustomPainter {
  const _HubRoute(this.stops, this.focus);
  final List<Offset> stops;
  final int focus;

  @override
  void paint(Canvas canvas, Size size) {
    final points = stops
        .map((p) => Offset(p.dx * size.width, p.dy * size.height))
        .toList();
    final center = Offset(size.width * .49, size.height * .57);
    final glowRect = Rect.fromCenter(
      center: center,
      width: size.width * .76,
      height: size.height * .57,
    );
    canvas.drawOval(
      glowRect,
      Paint()
        ..shader = const RadialGradient(
          colors: [Color(0xbafffbff), Color(0x00ffffff)],
        ).createShader(glowRect),
    );
    final path = Path()..moveTo(points.first.dx, points.first.dy);
    for (var i = 1; i < points.length; i++) {
      final a = points[i - 1], b = points[i], middle = (a.dy + b.dy) / 2;
      path.cubicTo(a.dx, middle, b.dx, middle, b.dx, b.dy);
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = const Color(0x389ccfe0)
        ..strokeWidth = 18
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );
    canvas.drawPath(
      path,
      Paint()
        ..color = Colors.white
        ..strokeWidth = 10
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );
    canvas.drawPath(
      path,
      Paint()
        ..color = const Color(0xffffd23f)
        ..strokeWidth = 2
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );
    final p = points[focus];
    final halo = Rect.fromCircle(center: p, radius: 48);
    canvas.drawCircle(
      p,
      48,
      Paint()
        ..shader = const RadialGradient(
          colors: [Color(0xb8fff0ac), Color(0x00fff0ac)],
        ).createShader(halo),
    );
    for (var i = 0; i < 23; i++) {
      final x = size.width * ((i * 191 % 913) + 42) / 1000;
      final y = size.height * ((i * 173 % 903) + 40) / 1000;
      canvas.drawCircle(
        Offset(x, y),
        1.6 + (i % 3) * .65,
        Paint()..color = const Color(0xb4ffffff),
      );
    }
  }

  @override
  bool shouldRepaint(_HubRoute oldDelegate) => oldDelegate.focus != focus;
}
