// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'entry_theme.dart';
import 'labna_brand.dart';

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
    required this.startAtRoleSelection,
    required this.leaving,
    this.message,
  });

  final EntryTheme palette;
  final Widget Function(String scene) avatar;
  final ScrollController scrollController;
  final VoidCallback? onStudent, onTeacher;
  final VoidCallback onRetry, onToggleTheme;
  final bool startAtRoleSelection, leaving;
  final String? message;

  @override
  State<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends State<WelcomeScreen> {
  late bool choosingRole = widget.startAtRoleSelection;
  late bool peek = !widget.startAtRoleSelection;

  void showRoles(bool show) {
    if (widget.leaving) return;
    if (widget.scrollController.hasClients) widget.scrollController.jumpTo(0);
    setState(() {
      choosingRole = show;
      peek = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final palette = widget.palette;
    final reduce = MediaQuery.disableAnimationsOf(context);
    final scene = widget.leaving
        ? 'exit'
        : peek && !reduce
        ? 'welcome-peek'
        : 'steady';

    return PopScope(
      canPop: !choosingRole,
      onPopInvokedWithResult: (popped, _) {
        if (!popped && choosingRole) showRoles(false);
      },
      child: Theme(
        data: palette.data,
        child: Stack(
          fit: StackFit.expand,
          children: [
            EntryBackdrop(
              palette: palette,
              sunHeight: MediaQuery.orientationOf(context) == Orientation.landscape
                  ? .25
                  : .16,
            ),
            SafeArea(
              child: LayoutBuilder(
                builder: (context, viewport) {
                  final wide =
                      viewport.maxWidth >= 760 &&
                      viewport.maxWidth > viewport.maxHeight;
                  final inset = wide ? 44.0 : 20.0;
                  final compact = viewport.maxHeight < 540;
                  final headerHeight = wide ? 104.0 : 78.0;
                  final avatarHeight = wide
                      ? (viewport.maxHeight * .68).clamp(220.0, 540.0)
                      : (viewport.maxHeight * .44).clamp(174.0, 400.0);

                  final mascot = SizedBox(
                    key: const ValueKey('welcome-mascot'),
                    height: avatarHeight,
                    width: wide ? double.infinity : avatarHeight * 1.28,
                    child: Stack(
                      fit: StackFit.expand,
                      children: [
                        IgnorePointer(child: widget.avatar(scene)),
                        if (!widget.leaving)
                          PositionedDirectional(
                            top: wide ? 8 : 2,
                            start: wide ? 0 : 4,
                            child: EntrySpeech(
                              palette: palette,
                              child: Text(
                                'أهلًا! أنا لَبِنة',
                                style: palette.heading(wide ? 24 : 18),
                              ),
                            ),
                          ),
                      ],
                    ),
                  );
                  final actions = ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 570),
                    child: _WelcomeActions(
                      widget: widget,
                      choosingRole: choosingRole,
                      onStart: () => showRoles(true),
                      wide: wide,
                      compact: compact,
                    ),
                  );
                  return SingleChildScrollView(
                    controller: widget.scrollController,
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 1440),
                        child: Padding(
                          padding: EdgeInsets.symmetric(horizontal: inset),
                          child: Column(
                            children: [
                              SizedBox(
                                height: headerHeight,
                                child: Row(
                                  mainAxisAlignment:
                                      MainAxisAlignment.spaceBetween,
                                  children: [
                                    LabnaWordmark(width: wide ? 132 : 101),
                                    choosingRole
                                        ? EntryRoundControl(
                                            palette: palette,
                                            icon: Icons.arrow_back_rounded,
                                            tooltip: 'رجوع',
                                            onPressed: () => showRoles(false),
                                          )
                                        : EntryRoundControl(
                                            palette: palette,
                                            icon: palette.dark
                                                ? Icons.light_mode_outlined
                                                : Icons.dark_mode_outlined,
                                            tooltip: palette.dark
                                                ? 'الوضع الفاتح'
                                                : 'الوضع الداكن',
                                            onPressed: widget.onToggleTheme,
                                          ),
                                  ],
                                ),
                              ),
                              ConstrainedBox(
                                constraints: BoxConstraints(
                                  minHeight:
                                      (viewport.maxHeight - headerHeight - 20)
                                          .clamp(0.0, double.infinity),
                                ),
                                child: Center(
                                  child: wide
                                      ? Row(
                                          children: [
                                            Expanded(child: mascot),
                                            const SizedBox(width: 32),
                                            Expanded(
                                              child: Center(child: actions),
                                            ),
                                          ],
                                        )
                                      : Column(
                                          mainAxisSize: MainAxisSize.min,
                                          children: [
                                            mascot,
                                            const SizedBox(height: 8),
                                            actions,
                                          ],
                                        ),
                                ),
                              ),
                              const SizedBox(height: 20),
                            ],
                          ),
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _WelcomeActions extends StatelessWidget {
  const _WelcomeActions({
    required this.widget,
    required this.choosingRole,
    required this.onStart,
    required this.wide,
    required this.compact,
  });

  final WelcomeScreen widget;
  final bool choosingRole, wide, compact;
  final VoidCallback onStart;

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
            choosingRole
                ? 'اختر كيف تبدأ رحلتك؟'
                : 'تعال نكتشف الذكاء الاصطناعي سوا!',
            textAlign: TextAlign.center,
            style: palette.heading(
              wide
                  ? 42
                  : compact
                  ? 27
                  : 33,
            ),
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
        SizedBox(height: wide ? 40 : 22),
        if (choosingRole)
          EntryChoiceGrid(
            children: [
              _RoleButton(
                label: 'أنا طالب',
                icon: Icons.school_outlined,
                color: EntryTheme.orange,
                depth: EntryTheme.orangeDepth,
                onPressed: widget.onStudent,
                wide: wide,
              ),
              _RoleButton(
                label: 'أنا معلم',
                icon: Icons.trending_up_rounded,
                color: EntryTheme.mint,
                depth: const Color(0xff168a7c),
                onPressed: widget.onTeacher,
                wide: wide,
              ),
            ],
          )
        else
          EntryRaisedButton(
            onPressed: onStart,
            child: Padding(
              padding: EdgeInsets.symmetric(vertical: wide ? 11 : 5),
              child: Text(
                'يلّا نبدأ!',
                style: palette
                    .heading(wide ? 30 : 25)
                    .copyWith(color: EntryTheme.navy),
              ),
            ),
          ),
      ],
    );
  }
}

class _RoleButton extends StatelessWidget {
  const _RoleButton({
    required this.label,
    required this.icon,
    required this.color,
    required this.depth,
    required this.onPressed,
    required this.wide,
  });

  final String label;
  final IconData icon;
  final Color color, depth;
  final VoidCallback? onPressed;
  final bool wide;

  @override
  Widget build(BuildContext context) => EntryRaisedButton(
    onPressed: onPressed,
    color: color,
    depth: depth,
    child: Padding(
      padding: EdgeInsets.symmetric(vertical: wide ? 17 : 8),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: wide ? 38 : 28),
          const SizedBox(height: 7),
          Text(label, style: const EntryTheme(false).heading(wide ? 28 : 21)),
        ],
      ),
    ),
  );
}
