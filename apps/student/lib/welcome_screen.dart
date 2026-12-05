// Keep the welcome screen on the app's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'labna_brand.dart';

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({
    super.key,
    required this.avatar,
    required this.scrollController,
    required this.onStudent,
    required this.onTeacher,
    required this.onRetry,
    this.studentSelected = false,
    this.teacherSelected = false,
    this.message,
  });

  final Widget avatar;
  final ScrollController scrollController;
  final VoidCallback? onStudent;
  final VoidCallback? onTeacher;
  final VoidCallback onRetry;
  final String? message;
  final bool studentSelected;
  final bool teacherSelected;

  @override
  Widget build(BuildContext context) => Stack(
    fit: StackFit.expand,
    children: [
      const _WelcomeBackground(),
      SafeArea(
        child: LayoutBuilder(
          builder: (context, bounds) {
            final sideBySide =
                bounds.maxWidth >= 760 && bounds.maxWidth > bounds.maxHeight;
            final tablet = bounds.maxWidth >= 760;
            final padding = tablet ? 48.0 : 24.0;
            final heroHeight = sideBySide
                ? (bounds.maxHeight * .65).clamp(350.0, 560.0)
                : (bounds.maxHeight * .50).clamp(244.0, 650.0);
            final hero = _MascotHero(height: heroHeight, child: avatar);
            final roles = _RoleSelection(
              message: message,
              onRetry: onRetry,
              onStudent: onStudent,
              onTeacher: onTeacher,
              studentSelected: studentSelected,
              teacherSelected: teacherSelected,
            );

            return SingleChildScrollView(
              controller: scrollController,
              padding: EdgeInsets.fromLTRB(padding, 0, padding, 28),
              child: Center(
                child: ConstrainedBox(
                  constraints: BoxConstraints(
                    maxWidth: sideBySide ? 1056 : 560,
                  ),
                  child: Column(
                    children: [
                      Stack(
                        children: [
                          if (sideBySide)
                            Row(
                              children: [
                                Expanded(child: hero),
                                const SizedBox(width: 48),
                                Expanded(
                                  child: Padding(
                                    padding: const EdgeInsets.only(top: 48),
                                    child: roles,
                                  ),
                                ),
                              ],
                            )
                          else ...[
                            hero,
                            const SizedBox(height: 24),
                          ],
                          const PositionedDirectional(
                            top: 10,
                            start: 0,
                            child: IgnorePointer(
                              child: LabnaWordmark(width: 96),
                            ),
                          ),
                        ],
                      ),
                      if (!sideBySide) roles,
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    ],
  );
}

class _WelcomeBackground extends StatelessWidget {
  const _WelcomeBackground();

  @override
  Widget build(BuildContext context) => const DecoratedBox(
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [Color(0xffe2d7fa), Color(0xfff8f1fb), Color(0xfffffdfd)],
        stops: [0, .44, .8],
      ),
    ),
    child: DecoratedBox(
      decoration: BoxDecoration(
        gradient: RadialGradient(
          center: Alignment(-.78, -.55),
          radius: .8,
          colors: [Color(0xcaffdfce), Color(0x00ffdfce)],
        ),
      ),
    ),
  );
}

class _MascotHero extends StatelessWidget {
  const _MascotHero({required this.height, required this.child});

  final double height;
  final Widget child;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      SizedBox(
        height: height,
        width: double.infinity,
        child: Stack(
          fit: StackFit.expand,
          children: [
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: Alignment(0, -.12),
                  radius: .48,
                  colors: [Color(0xeafffbff), Color(0x00fffbff)],
                ),
              ),
            ),
            Align(
              alignment: const Alignment(0, .66),
              child: Container(
                width: height * .51,
                height: height * .026,
                decoration: const BoxDecoration(
                  boxShadow: [
                    BoxShadow(color: Color(0x447d62bd), blurRadius: 22),
                  ],
                  borderRadius: BorderRadius.all(Radius.elliptical(160, 14)),
                ),
              ),
            ),
            child,
          ],
        ),
      ),
    ],
  );
}

class _RoleSelection extends StatelessWidget {
  const _RoleSelection({
    required this.message,
    required this.onRetry,
    required this.onStudent,
    required this.onTeacher,
    required this.studentSelected,
    required this.teacherSelected,
  });

  final String? message;
  final VoidCallback onRetry;
  final VoidCallback? onStudent;
  final VoidCallback? onTeacher;
  final bool studentSelected;
  final bool teacherSelected;

  @override
  Widget build(BuildContext context) {
    const alignment = TextAlign.center;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(
            'اختر كيف تبدأ رحلتك؟',
            textAlign: alignment,
            style: Theme.of(context).textTheme.headlineLarge,
          ),
        ),
        if (message case final error?) ...[
          const SizedBox(height: 12),
          Semantics(
            liveRegion: true,
            child: Text(
              error,
              textAlign: alignment,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
          TextButton(onPressed: onRetry, child: const Text('إعادة المحاولة')),
        ],
        const SizedBox(height: 22),
        _RoleButton(
          title: 'أنا طالب',
          icon: Icons.rocket_launch_outlined,
          fill: const Color(0xfffff0e9),
          accent: const Color(0xffffd8c5),
          foreground: const Color(0xff743c35),
          onPressed: onStudent,
          selected: studentSelected,
        ),
        const SizedBox(height: 16),
        _RoleButton(
          title: 'أنا معلم',
          icon: Icons.school_outlined,
          fill: const Color(0xfff0ebfb),
          accent: const Color(0xffe2d8fa),
          foreground: const Color(0xff504081),
          onPressed: onTeacher,
          selected: teacherSelected,
        ),
      ],
    );
  }
}

class _RoleButton extends StatelessWidget {
  const _RoleButton({
    required this.title,
    required this.icon,
    required this.fill,
    required this.accent,
    required this.foreground,
    required this.onPressed,
    required this.selected,
  });

  final String title;
  final IconData icon;
  final Color fill;
  final Color accent;
  final Color foreground;
  final VoidCallback? onPressed;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    final duration = MediaQuery.disableAnimationsOf(context)
        ? Duration.zero
        : const Duration(milliseconds: 160);
    final button = TextButton(
      onPressed: onPressed,
      style:
          TextButton.styleFrom(
            backgroundColor: fill,
            disabledBackgroundColor: selected ? accent : fill,
            foregroundColor: foreground,
            disabledForegroundColor: foreground,
            overlayColor: foreground,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(36),
              side: const BorderSide(color: Colors.white),
            ),
            elevation: 3,
            shadowColor: const Color(0x33524283),
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
            minimumSize: const Size(0, 94),
            animationDuration: duration,
          ).copyWith(
            elevation: WidgetStateProperty.resolveWith((states) {
              if (states.contains(WidgetState.pressed)) return 1;
              if (states.contains(WidgetState.hovered)) return 6;
              return 3;
            }),
          ),
      child: Row(
        children: [
          CircleAvatar(
            backgroundColor: accent,
            foregroundColor: foreground,
            radius: 30,
            child: Icon(icon, size: 31),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Text(
              title,
              style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800),
            ),
          ),
          const SizedBox(width: 6),
          const Icon(Icons.arrow_forward_ios_rounded, size: 17),
          const SizedBox(width: 4),
        ],
      ),
    );
    return AnimatedScale(
      scale: duration != Duration.zero && selected ? .98 : 1,
      duration: duration,
      curve: Curves.easeOutCubic,
      child: button,
    );
  }
}
