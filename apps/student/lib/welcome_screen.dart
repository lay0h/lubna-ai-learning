import 'dart:async';

// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'entry_theme.dart';

typedef WelcomeAvatar = Widget Function(
  String scene,
  ValueChanged<bool> onStatus,
  Rect region,
);

enum _WelcomePhase { closeUp, entrance, roles }

class WelcomeScreen extends StatefulWidget {
  const WelcomeScreen({
    super.key,
    required this.palette,
    required this.avatar,
    required this.scrollController,
    required this.onStudent,
    required this.onTeacher,
    required this.onRetry,
    required this.onToggleTheme,
    required this.playIntroduction,
    required this.initialRoleScene,
    required this.fullCanvas,
    this.studentSelected = false,
    this.teacherSelected = false,
    this.message,
  });

  final EntryTheme palette;
  final WelcomeAvatar avatar;
  final ScrollController scrollController;
  final VoidCallback? onStudent;
  final VoidCallback? onTeacher;
  final VoidCallback onRetry;
  final VoidCallback onToggleTheme;
  final bool playIntroduction;
  final String initialRoleScene;
  final bool fullCanvas;
  final String? message;
  final bool studentSelected;
  final bool teacherSelected;

  @override
  State<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends State<WelcomeScreen> {
  _WelcomePhase? phase;
  Timer? timer;
  bool started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!widget.playIntroduction || MediaQuery.disableAnimationsOf(context)) {
      timer?.cancel();
      phase = _WelcomePhase.roles;
    } else if (phase == null) {
      phase = _WelcomePhase.closeUp;
      // Keep the entry usable on devices where WebGL cannot initialize.
      timer = Timer(const Duration(seconds: 4), _start);
    }
  }

  void _start() {
    if (phase != _WelcomePhase.closeUp || started) return;
    started = true;
    timer?.cancel();
    timer = Timer(EntryTheme.intro, () {
      setState(() => phase = _WelcomePhase.entrance);
      timer = Timer(EntryTheme.entrance, _showRoles);
    });
  }

  void _showRoles() {
    timer?.cancel();
    if (phase != _WelcomePhase.roles) {
      setState(() => phase = _WelcomePhase.roles);
    }
  }

  @override
  void dispose() {
    timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final palette = widget.palette;
    final closeUp = phase == _WelcomePhase.closeUp;
    final roles = phase == _WelcomePhase.roles;
    final leaving = widget.studentSelected || widget.teacherSelected;
    final scene = switch (phase) {
      _WelcomePhase.closeUp => 'intro',
      _WelcomePhase.entrance => 'entrance',
      _ => leaving ? 'exit' : widget.initialRoleScene,
    };
    final reduce = MediaQuery.disableAnimationsOf(context);
    return Theme(
      data: palette.data,
      child: LayoutBuilder(
        builder: (context, bounds) {
          final wide =
              bounds.maxWidth >= 760 && bounds.maxWidth > bounds.maxHeight;
          final inset = bounds.maxWidth >= 760 ? 44.0 : 22.0;
          final gutter = MediaQuery.paddingOf(context);
          final heroHeight = wide
              ? bounds.maxHeight
              : (bounds.maxHeight * .51).clamp(174.0, 560.0);
          final heroWidth = wide ? bounds.maxWidth * .51 : bounds.maxWidth;
          final hero = closeUp
              ? Offset.zero & bounds.biggest
              : Rect.fromLTWH(
                  bounds.maxWidth - heroWidth,
                  0,
                  heroWidth,
                  heroHeight,
                );
          final canvas = widget.fullCanvas
              ? Offset.zero & bounds.biggest
              : hero;
          final region = Rect.fromLTWH(
            (hero.left - canvas.left) / canvas.width,
            0,
            hero.width / canvas.width,
            hero.height / canvas.height,
          );
          final showLeftControls = !closeUp || reduce;
          return Stack(
            fit: StackFit.expand,
            children: [
              EntryBackdrop(palette: palette, closeUp: closeUp),
              SingleChildScrollView(
                controller: widget.scrollController,
                child: ConstrainedBox(
                  constraints: BoxConstraints(minHeight: bounds.maxHeight),
                  child: Stack(
                    clipBehavior: Clip.hardEdge,
                    children: [
                      if (roles)
                        SizedBox(
                          width: bounds.maxWidth,
                          child: Padding(
                            padding: EdgeInsets.fromLTRB(
                              inset,
                              wide
                                  ? (bounds.maxHeight * .30).clamp(78.0, 236.0)
                                  : heroHeight + 2,
                              wide ? heroWidth + 12 : inset,
                              gutter.bottom + 22,
                            ),
                            child: Align(
                              alignment: wide
                                  ? Alignment.centerLeft
                                  : Alignment.topCenter,
                              child: ConstrainedBox(
                                constraints: const BoxConstraints(
                                  maxWidth: 510,
                                ),
                                child: _RoleSelection(widget: widget),
                              ),
                            ),
                          ),
                        )
                      else
                        SizedBox(
                          width: bounds.maxWidth,
                          height: bounds.maxHeight,
                        ),
                      Positioned.fromRect(
                        rect: canvas,
                        child: IgnorePointer(
                          child: widget.avatar(scene, (_) => _start(), region),
                        ),
                      ),
                      if (roles && widget.fullCanvas && !leaving)
                        PositionedDirectional(
                          top: gutter.top + 80,
                          start: inset,
                          child: EntrySpeech(
                            palette: palette,
                            child: Text(
                              'أهلًا! أنا لَبِنة',
                              style: palette.heading(22),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              if (closeUp)
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 0,
                  height: (bounds.maxHeight * .32).clamp(125.0, 340.0),
                  child: IgnorePointer(
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          stops: const [0, .76],
                          colors: [
                            palette.background.withValues(alpha: 0),
                            palette.background.withValues(alpha: .93),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              if (closeUp)
                Positioned(
                  left: 20,
                  right: 20,
                  bottom:
                      gutter.bottom +
                      (bounds.maxHeight * .09).clamp(22.0, 112.0),
                  child: IgnorePointer(
                    child: Center(
                      child: TweenAnimationBuilder<double>(
                        tween: Tween(begin: 0, end: 1),
                        duration: const Duration(milliseconds: 620),
                        curve: EntryTheme.ease,
                        builder: (context, value, child) => Opacity(
                          opacity: value,
                          child: Transform.translate(
                            offset: Offset(0, 12 * (1 - value)),
                            child: child,
                          ),
                        ),
                        child: EntryWordmark(palette: palette, large: true),
                      ),
                    ),
                  ),
                ),
              if (showLeftControls)
                PositionedDirectional(
                  top: gutter.top + 9,
                  start: inset,
                  end: inset,
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      EntryWordmark(palette: palette),
                      const Spacer(),
                      if (!roles)
                        TextButton(
                          onPressed: _showRoles,
                          child: const Text('تخطّي المقدمة'),
                        ),
                      EntryRoundControl(
                        palette: palette,
                        icon: palette.dark
                            ? Icons.light_mode_outlined
                            : Icons.dark_mode_outlined,
                        tooltip: palette.dark ? 'الوضع الفاتح' : 'الوضع الداكن',
                        onPressed: widget.onToggleTheme,
                      ),
                    ],
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}

class _RoleSelection extends StatelessWidget {
  const _RoleSelection({required this.widget});

  final WelcomeScreen widget;

  @override
  Widget build(BuildContext context) {
    final palette = widget.palette;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Semantics(
          header: true,
          child: Text(
            'تعال نكتشف الذكاء الاصطناعي سوا!',
            textAlign: TextAlign.center,
            style: palette.heading(34),
          ),
        ),
        const SizedBox(height: 19),
        Text(
          'اختر كيف تبدأ رحلتك؟',
          textAlign: TextAlign.center,
          style: TextStyle(
            color: palette.ink,
            fontSize: 16,
            fontWeight: FontWeight.w700,
          ),
        ),
        if (widget.message case final error?) ...[
          const SizedBox(height: EntryTheme.compactGap),
          Semantics(
            liveRegion: true,
            child: Text(
              error,
              textAlign: TextAlign.center,
              style: TextStyle(color: palette.error),
            ),
          ),
          TextButton(
            onPressed: widget.onRetry,
            child: const Text('إعادة المحاولة'),
          ),
        ],
        const SizedBox(height: 8),
        EntryRaisedButton(
          onPressed: widget.onStudent,
          child: Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 10,
            children: [
              const Icon(Icons.rocket_launch_rounded),
              const Text(
                'يلّا نبدأ!',
                style: TextStyle(fontSize: 23, fontWeight: FontWeight.w800),
              ),
              DecoratedBox(
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: .55),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Padding(
                  padding: EdgeInsets.symmetric(horizontal: 9, vertical: 1),
                  child: Text(
                    'أنا طالب',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ],
          ),
        ),
        TextButton(
          onPressed: widget.onTeacher,
          style: TextButton.styleFrom(
            foregroundColor: palette.ink,
            minimumSize: const Size(0, 48),
          ),
          child: const Text(
            'أنا معلم',
            style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
          ),
        ),
      ],
    );
  }
}
