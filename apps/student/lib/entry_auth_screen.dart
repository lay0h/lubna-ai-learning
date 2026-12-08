// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'entry_theme.dart';

class EntryAuthScreen extends StatelessWidget {
  const EntryAuthScreen({
    super.key,
    required this.palette,
    required this.avatar,
    required this.form,
    required this.scrollController,
    required this.onBack,
    required this.onToggleTheme,
    required this.companionMessage,
    this.message,
  });

  final EntryTheme palette;
  final Widget avatar;
  final Widget form;
  final ScrollController scrollController;
  final VoidCallback onBack;
  final VoidCallback onToggleTheme;
  final String companionMessage;
  final String? message;

  @override
  Widget build(BuildContext context) => Theme(
    data: palette.data,
    child: Stack(
      fit: StackFit.expand,
      children: [
        EntryBackdrop(palette: palette),
        SafeArea(
          child: LayoutBuilder(
            builder: (context, viewport) {
              final wide =
                  viewport.maxWidth >= 740 &&
                  viewport.maxWidth > viewport.maxHeight;
              final compact = viewport.maxHeight < 460 && !wide;
              final back = EntryRoundControl(
                palette: palette,
                icon: Icons.arrow_forward_rounded,
                tooltip: 'رجوع',
                onPressed: onBack,
              );
              final wordmark = EntryWordmark(palette: palette);
              final panel = DecoratedBox(
                decoration: BoxDecoration(
                  border: Border.all(color: palette.line),
                  color: palette.surface,
                  borderRadius: BorderRadius.circular(EntryTheme.panelRadius),
                  boxShadow: [
                    BoxShadow(
                      color: palette.shadow,
                      offset: const Offset(0, 6),
                    ),
                  ],
                ),
                child: Padding(
                  padding: EdgeInsets.all(wide ? 28 : 20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (message case final error?) ...[
                        Semantics(
                          liveRegion: true,
                          child: Text(
                            error,
                            style: TextStyle(color: palette.error),
                          ),
                        ),
                        const SizedBox(height: EntryTheme.compactGap),
                      ],
                      form,
                    ],
                  ),
                ),
              );
              final mascot = SizedBox(
                height: wide
                    ? (viewport.maxHeight * .68).clamp(200.0, 455.0)
                    : (viewport.maxHeight * .26).clamp(132.0, 300.0),
                width: double.infinity,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    Padding(
                      padding: const EdgeInsets.only(top: 28),
                      child: avatar,
                    ),
                    Align(
                      alignment: AlignmentDirectional.topStart,
                      child: EntrySpeech(
                        palette: palette,
                        child: Text(
                          companionMessage,
                          style: palette.heading(19),
                        ),
                      ),
                    ),
                  ],
                ),
              );
              return SingleChildScrollView(
                controller: scrollController,
                padding: EdgeInsets.fromLTRB(wide ? 36 : 22, 8, wide ? 36 : 22, 26),
                child: Center(
                  child: ConstrainedBox(
                    constraints: BoxConstraints(maxWidth: wide ? 1000 : 510),
                    child: Column(
                      children: [
                        Row(
                          children: [
                            back,
                            const Spacer(),
                            wordmark,
                            const Spacer(),
                            EntryRoundControl(
                              palette: palette,
                              icon: palette.dark
                                  ? Icons.light_mode_outlined
                                  : Icons.dark_mode_outlined,
                              tooltip: palette.dark
                                  ? 'الوضع الفاتح'
                                  : 'الوضع الداكن',
                              onPressed: onToggleTheme,
                            ),
                          ],
                        ),
                        const SizedBox(height: 14),
                        if (wide)
                          Row(
                            spacing: 28,
                            children: [
                              Expanded(child: mascot),
                              Expanded(child: panel),
                            ],
                          )
                        else ...[
                          if (!compact) mascot,
                          const SizedBox(height: 8),
                          panel,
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
