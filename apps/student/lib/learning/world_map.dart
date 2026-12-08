// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'world_theme.dart';

String _status(Map<String, dynamic> node) => switch (node['state']) {
  'available' => 'متاح',
  'current' => 'قيد التقدّم',
  'completed' => 'مكتمل',
  'locked' => 'مقفل',
  _ => 'قيد الإعداد',
};

bool _checkpoint(Map<String, dynamic> node) =>
    node['checkpoint'] == true ||
    node['approval'] != null ||
    (node['requires'] is List && (node['requires'] as List).isNotEmpty);

class WorldMap extends StatefulWidget {
  const WorldMap({
    super.key,
    required this.world,
    required this.avatar,
    required this.onOpen,
    this.selection,
    this.onSelect,
  });
  final Map<String, dynamic> world;
  final Widget avatar;
  final ValueChanged<String> onOpen;
  final ValueChanged<int>? onSelect;
  final int? selection;

  @override
  State<WorldMap> createState() => _WorldMapState();
}

class _WorldMapState extends State<WorldMap> {
  late int? selection = widget.selection;
  bool approaching = false;
  final currentNode = GlobalKey();
  List<Map<String, dynamic>> get nodes =>
      (widget.world['lessons'] as List).cast();

  @override
  void initState() {
    super.initState();
    if (widget.selection == null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (currentNode.currentContext case final context?) {
          Scrollable.ensureVisible(context, alignment: .25);
        }
      });
    }
  }

  Future<void> select(int index) async {
    if (approaching) return;
    final node = nodes[index];
    final playable = [
      'available',
      'current',
      'completed',
    ].contains(node['state']);
    setState(() {
      selection = index;
      approaching = playable;
    });
    widget.onSelect?.call(index);
    if (!playable) return;
    if (!MediaQuery.disableAnimationsOf(context)) {
      await Future<void>.delayed(const Duration(milliseconds: 400));
    }
    if (mounted) {
      setState(() => approaching = false);
      widget.onOpen(node['id'] as String);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = WorldTheme.forId(widget.world['id'] as String);
    final current = nodes.indexWhere((node) => node['state'] == 'current');
    final next = nodes.indexWhere((node) => node['state'] == 'available');
    final target =
        selection ??
        (current >= 0
            ? current
            : next >= 0
            ? next
            : 0);
    final active = nodes[target];
    final state = active['state'] as String? ?? 'unfinished';
    final available = ['available', 'current', 'completed'].contains(state);
    final reduce = MediaQuery.disableAnimationsOf(context);
    return Column(
      children: [
        Expanded(
          child: Stack(
            fit: StackFit.expand,
            children: [
              RoadmapBackdrop(theme),
              LayoutBuilder(
                builder: (context, bounds) {
                  final width = bounds.maxWidth;
                  final tablet = width >= 600;
                  final step = ((bounds.maxHeight - 54) / nodes.length).clamp(
                    137.0,
                    tablet ? 285.0 : 190.0,
                  );
                  final diameter = tablet ? 84.0 : 66.0;
                  final companion = tablet ? 104.0 : 78.0;
                  final startingY = tablet ? 140.0 : 105.0;
                  final height = step * (nodes.length - 1) + startingY + 76;
                  Offset at(int index) => Offset(
                    width * (index.isEven ? .70 : .30),
                    step * index + startingY,
                  );
                  final location = at(target);
                  final propWidth = (width * .29).clamp(74.0, 154.0);
                  return SingleChildScrollView(
                    key: PageStorageKey(widget.world['id']),
                    child: SizedBox(
                      width: width,
                      height: height,
                      child: Stack(
                        children: [
                          Positioned.fill(
                            child: CustomPaint(
                              painter: _PathPainter(
                                List.generate(nodes.length, at),
                                theme.ink,
                                theme.horizon,
                                nodes
                                    .map((node) => node['state'] == 'completed')
                                    .toList(),
                              ),
                            ),
                          ),
                          for (var i = 0; i < nodes.length - 1; i++)
                            Positioned(
                              top: at(i).dy + step * .23,
                              left:
                                  width * (i.isEven ? .19 : .81) -
                                  propWidth / 2,
                              width: propWidth,
                              height: propWidth * .83,
                              child: IgnorePointer(
                                child: Image.asset(
                                  theme.roadmapProps,
                                  key: ValueKey(
                                    'roadmap-prop-${theme.assetKey}-$i',
                                  ),
                                  excludeFromSemantics: true,
                                  fit: BoxFit.contain,
                                ),
                              ),
                            ),
                          for (var i = 0; i < nodes.length; i++)
                            Positioned(
                              top: at(i).dy - diameter / 2,
                              left: at(i).dx - diameter / 2,
                              child: _Node(
                                key: i == target ? currentNode : null,
                                node: nodes[i],
                                theme: theme,
                                selected: i == target,
                                diameter: diameter,
                                label: _checkpoint(nodes[i])
                                    ? '${_status(nodes[i])}، محطة تحدٍ'
                                    : _status(nodes[i]),
                                onTap: () => select(i),
                              ),
                            ),
                          for (var i = 0; i < nodes.length; i++)
                            Positioned(
                              top: at(i).dy - 29,
                              left: i.isEven ? width * .07 : width * .50,
                              width: width * .40,
                              child: ExcludeSemantics(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      nodes[i]['title'] as String,
                                      style: TextStyle(
                                        color: theme.ink,
                                        fontSize: tablet ? 21 : 17,
                                        fontWeight: FontWeight.w800,
                                      ),
                                    ),
                                    const SizedBox(height: 5),
                                    Text(
                                      _checkpoint(nodes[i])
                                          ? 'محطة تحدٍ · ${_status(nodes[i])}'
                                          : _status(nodes[i]),
                                      style: TextStyle(
                                        color: theme.ink,
                                        fontSize: 13,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          AnimatedPositioned(
                            duration: reduce
                                ? Duration.zero
                                : const Duration(milliseconds: 460),
                            curve: Curves.easeInOutCubic,
                            top: location.dy - diameter / 2 - companion * .88,
                            left: location.dx - companion / 2,
                            width: companion,
                            height: companion * .91,
                            child: IgnorePointer(
                              child: ExcludeSemantics(child: widget.avatar),
                            ),
                          ),
                        ],
                      ),
                    ),
                  );
                },
              ),
            ],
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 14),
            child: SizedBox(
              width: 490,
              child: available
                  ? FilledButton(
                      onPressed: approaching ? null : () => select(target),
                      child: Text(switch (state) {
                        'current' => 'أكمل رحلتك',
                        'completed' => 'راجع النشاط',
                        _ => 'ابدأ النشاط',
                      }),
                    )
                  : Text(switch ((state, active['reason'], active['id'])) {
                      ('locked', 'TEACHER_APPROVAL_REQUIRED', _) =>
                        'ينتظر هذا التحدي موافقة المعلّم.',
                      ('locked', _, 'secret-case') =>
                        'أكمل القضايا الأربع لفتح القضية السرية.',
                      ('locked', _, _) =>
                        'أكمل المتطلبات السابقة لفتح هذا التحدي.',
                      _ => 'هذا الدرس قيد الإعداد.',
                    }, textAlign: TextAlign.center),
            ),
          ),
        ),
      ],
    );
  }
}

class _Node extends StatelessWidget {
  const _Node({
    super.key,
    required this.node,
    required this.theme,
    required this.selected,
    required this.diameter,
    required this.label,
    required this.onTap,
  });

  final Map<String, dynamic> node;
  final WorldTheme theme;
  final bool selected;
  final double diameter;
  final String label;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) {
    final icon = switch (node['state']) {
      'available' =>
        _checkpoint(node) ? Icons.diamond_outlined : Icons.play_arrow_rounded,
      'current' => Icons.flag_rounded,
      'completed' => Icons.check_rounded,
      'locked' => Icons.lock_rounded,
      _ => Icons.hourglass_empty_rounded,
    };
    final usable =
        node['state'] == 'available' ||
        node['state'] == 'current' ||
        node['state'] == 'completed';
    return Semantics(
      label: "${node['title']}، $label",
      button: true,
      selected: selected,
      child: Material(
        color: Colors.transparent,
        shape: const CircleBorder(),
        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onTap,
          child: Ink(
            width: diameter,
            height: diameter,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(color: Colors.white, width: selected ? 4 : 2),
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: usable
                    ? [Colors.white, theme.glow]
                    : [const Color(0xfff1eaf1), const Color(0xffd4c9d9)],
              ),
              boxShadow: [
                if (selected)
                  BoxShadow(
                    color: theme.glow.withValues(alpha: .75),
                    blurRadius: 20,
                    spreadRadius: 4,
                  ),
                BoxShadow(
                  color: theme.ink.withValues(alpha: .44),
                  offset: const Offset(0, 6),
                ),
                BoxShadow(
                  color: theme.ink.withValues(alpha: .22),
                  offset: const Offset(1, 10),
                  blurRadius: 13,
                ),
              ],
            ),
            child: Icon(icon, color: theme.ink, size: 31),
          ),
        ),
      ),
    );
  }
}

class _PathPainter extends CustomPainter {
  const _PathPainter(this.points, this.ink, this.surface, this.completed);
  final List<Offset> points;
  final Color ink, surface;
  final List<bool> completed;

  @override
  void paint(Canvas canvas, Size size) {
    final path = Path()..moveTo(points.first.dx, points.first.dy);
    for (var i = 1; i < points.length; i++) {
      final a = points[i - 1], b = points[i], middle = (a.dy + b.dy) / 2;
      path.cubicTo(a.dx, middle, b.dx, middle, b.dx, b.dy);
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = ink.withValues(alpha: .18)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 45
        ..strokeCap = StrokeCap.round,
    );
    canvas.drawPath(
      path,
      Paint()
        ..color = surface.withValues(alpha: .95)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 37
        ..strokeCap = StrokeCap.round,
    );
    for (var i = 1; i < points.length; i++) {
      if (!completed[i - 1]) continue;
      final a = points[i - 1], b = points[i], middle = (a.dy + b.dy) / 2;
      canvas.drawPath(
        Path()
          ..moveTo(a.dx, a.dy)
          ..cubicTo(a.dx, middle, b.dx, middle, b.dx, b.dy),
        Paint()
          ..color = const Color(0xfffff3cd)
          ..strokeWidth = 15
          ..strokeCap = StrokeCap.round
          ..style = PaintingStyle.stroke,
      );
    }
    final marker = Paint()
      ..color = ink.withValues(alpha: .47)
      ..strokeWidth = 2.5
      ..strokeCap = StrokeCap.round;
    for (final metric in path.computeMetrics()) {
      for (var d = 12.0; d < metric.length - 6; d += 13) {
        final a = metric.getTangentForOffset(d)!,
            b = metric.getTangentForOffset(d + 5)!;
        canvas.drawLine(a.position, b.position, marker);
      }
    }
  }

  @override
  bool shouldRepaint(_PathPainter oldDelegate) => true;
}
