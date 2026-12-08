// Keep the welcome screen on the app's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'entry_theme.dart';

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({
    super.key,
    required this.palette,
    required this.onToggleTheme,
    required this.avatar,
    required this.scrollController,
    required this.onStudent,
    required this.onTeacher,
    required this.onRetry,
    this.studentSelected = false,
    this.teacherSelected = false,
    this.message,
  });

  final EntryTheme palette;
  final VoidCallback onToggleTheme;
  final Widget avatar;
  final ScrollController scrollController;
  final VoidCallback? onStudent;
  final VoidCallback? onTeacher;
  final VoidCallback onRetry;
  final String? message;
  final bool studentSelected;
  final bool teacherSelected;

  @override
  Widget build(BuildContext context) => Theme(
    data: palette.data,
    child: Stack(
      fit: StackFit.expand,
      children: [
        EntryBackdrop(palette: palette),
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
                palette: palette,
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
                        Row(
                          children: [
                            EntryWordmark(palette: palette),
                            const Spacer(),
                            EntryRoundControl(
                              palette: palette,
                              icon: palette.dark
                                  ? Icons.light_mode_outlined
                                  : Icons.dark_mode_outlined,
                              tooltip: palette.dark ? 'الوضع الفاتح' : 'الوضع الداكن',
                              onPressed: onToggleTheme,
                            ),
                          ],
                        ),
                        if (sideBySide)
                          Row(
                            children: [
                              Expanded(child: hero),
                              const SizedBox(width: 48),
                              Expanded(child: roles),
                            ],
                          )
                        else ...[
                          hero,
                          const SizedBox(height: 24),
                          roles,
                        ],
                      ],
                    ),
                  ),
                ),
              );
            },
          ),
        ),
      ],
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
    required this.palette,
    required this.message,
    required this.onRetry,
    required this.onStudent,
    required this.onTeacher,
    required this.studentSelected,
    required this.teacherSelected,
  });

  final EntryTheme palette;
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
            'تعال نكتشف الذكاء الاصطناعي سوا!',
            textAlign: alignment,
            style: palette.heading(34),
          ),
        ),
        const SizedBox(height: 12),
        const Text('اختر كيف تبدأ رحلتك؟', textAlign: alignment),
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
        Semantics(
          selected: studentSelected,
          child: EntryRaisedButton(
            onPressed: onStudent,
            child: const Wrap(
              alignment: WrapAlignment.center,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 10,
              children: [
                Icon(Icons.rocket_launch_rounded),
                Text('أنا طالب'),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Semantics(
          selected: teacherSelected,
          child: OutlinedButton.icon(
            onPressed: onTeacher,
            icon: const Icon(Icons.school_outlined),
            label: const Text('أنا معلم'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size(0, 48),
              backgroundColor: palette.surface,
              foregroundColor: palette.ink,
              side: BorderSide(color: palette.line),
            ),
          ),
        ),
      ],
    );
  }
}
