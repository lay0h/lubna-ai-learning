// ignore: deprecated_member_use
import 'package:flutter/material.dart';

enum EntryScene { sky, interests, map, lesson, wardrobe }

class EntryTheme {
  const EntryTheme(this.dark);

  final bool dark;
  static const navy = Color(0xff24304f);
  static const mutedInk = Color(0xff5b6480);
  static const orange = Color(0xffff8a3d);
  static const orangeDepth = Color(0xffd9651f);
  static const lavender = Color(0xff8b6cff);
  static const lilac = Color(0xffe9e2ff);
  static const coral = Color(0xffff7a59);
  static const sunshine = Color(0xffffd23f);
  static const sky = Color(0xffa9e4ff);
  static const mint = Color(0xff22b8a6);
  static const peach = Color(0xfffff3d6);

  static const compactGap = 12.0;
  static const panelRadius = 28.0;
  static const transition = Duration(milliseconds: 320);
  static const intro = Duration(milliseconds: 1150);
  static const entrance = Duration(milliseconds: 1490);
  static const exit = Duration(milliseconds: 440);
  static const ease = Curves.easeOutCubic;

  Color get background => dark ? const Color(0xff172139) : peach;
  Color get surface => dark ? const Color(0xff25334d) : Colors.white;
  Color get soft => dark ? const Color(0xff2d3d59) : const Color(0xfff6faff);
  Color get ink => dark ? const Color(0xfff7f9ff) : navy;
  Color get muted => dark ? const Color(0xffbdcbe3) : mutedInk;
  Color get line => dark ? const Color(0xff526783) : const Color(0xffbfd9e6);
  Color get action => orange;
  Color get onAction => navy;
  Color get error => dark ? const Color(0xffffbdbc) : const Color(0xffa03034);
  Color get shadow => dark ? const Color(0xff111a2c) : const Color(0xffbfd9e6);

  TextStyle heading(double size) => TextStyle(
    fontFamily: 'BalooBhaijaan2',
    fontVariations: const [FontVariation('wght', 800)],
    color: ink,
    fontSize: size,
    height: 1.16,
  );

  ThemeData get data {
    final scheme =
        ColorScheme.fromSeed(
          seedColor: mint,
          brightness: dark ? Brightness.dark : Brightness.light,
        ).copyWith(
          primary: dark ? const Color(0xff82e0ce) : const Color(0xff16756c),
          onPrimary: dark ? navy : Colors.white,
          secondaryContainer: dark
              ? const Color(0xff294e59)
              : const Color(0xffd6f5e6),
          onSecondaryContainer: ink,
          surface: surface,
          onSurface: ink,
          onSurfaceVariant: muted,
          outline: line,
          error: error,
        );
    OutlineInputBorder border(Color color, [double width = 1]) =>
        OutlineInputBorder(
          borderRadius: BorderRadius.circular(18),
          borderSide: BorderSide(color: color, width: width),
        );
    final text = ThemeData(
      brightness: scheme.brightness,
      fontFamily: 'BalooBhaijaan2',
    ).textTheme.apply(bodyColor: ink, displayColor: ink);
    return ThemeData(
      useMaterial3: true,
      fontFamily: 'BalooBhaijaan2',
      colorScheme: scheme,
      scaffoldBackgroundColor: background,
      textTheme: text.copyWith(
        headlineLarge: heading(34),
        titleLarge: heading(24),
        titleMedium: heading(20),
        bodyMedium: TextStyle(color: ink, fontSize: 16, height: 1.4),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: action,
          foregroundColor: onAction,
          minimumSize: const Size(0, 56),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(23),
          ),
        ),
      ),
      cardTheme: CardThemeData(
        color: surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(panelRadius),
          side: BorderSide(color: line),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: surface,
        selectedColor: scheme.secondaryContainer,
        side: BorderSide(color: line),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
        labelStyle: TextStyle(color: ink),
        secondaryLabelStyle: TextStyle(color: ink),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        color: orange,
        linearTrackColor: dark ? soft : const Color(0xffe6f4f1),
        borderRadius: BorderRadius.circular(12),
        linearMinHeight: 10,
      ),
      inputDecorationTheme: InputDecorationThemeData(
        filled: true,
        fillColor: soft,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 15,
        ),
        labelStyle: TextStyle(color: muted, fontFamily: 'IBMPlexSansArabic'),
        errorStyle: TextStyle(color: error),
        errorMaxLines: 3,
        border: border(line),
        enabledBorder: border(line),
        focusedBorder: border(scheme.primary, 2),
        errorBorder: border(error),
        focusedErrorBorder: border(error, 2),
      ),
    );
  }
}

class EntryBackdrop extends StatelessWidget {
  const EntryBackdrop({
    super.key,
    required this.palette,
    this.closeUp = false,
    this.scene = EntryScene.sky,
    this.child,
  });

  final EntryTheme palette;
  final bool closeUp;
  final EntryScene scene;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final colors = switch ((palette.dark, scene)) {
      (false, EntryScene.sky) => const [
        EntryTheme.sky,
        Color(0xffd9f4ff),
        EntryTheme.peach,
      ],
      (false, EntryScene.map) => const [
        EntryTheme.sky,
        Color(0xffd6f5e6),
        Color(0xffa8e6be),
      ],
      (false, EntryScene.interests) => const [
        EntryTheme.peach,
        Color(0xffffe9f0),
      ],
      (false, EntryScene.wardrobe) => const [
        Color(0xffffe9f0),
        EntryTheme.lilac,
      ],
      (false, EntryScene.lesson) => const [EntryTheme.lilac, EntryTheme.peach],
      (true, EntryScene.sky || EntryScene.map) => const [
        Color(0xff234875),
        Color(0xff1d3a52),
        Color(0xff192c39),
      ],
      (true, EntryScene.wardrobe || EntryScene.interests) => const [
        Color(0xff433252),
        Color(0xff252b47),
      ],
      (true, EntryScene.lesson) => const [Color(0xff34345b), Color(0xff29334a)],
    };
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: colors,
          stops: colors.length == 3 ? const [0, .42, 1] : null,
        ),
      ),
      child: CustomPaint(
        painter:
            !closeUp && (scene == EntryScene.sky || scene == EntryScene.map)
            ? _EntryLandscape(palette.dark, scene)
            : null,
        child: child,
      ),
    );
  }
}

class _EntryLandscape extends CustomPainter {
  const _EntryLandscape(this.dark, this.scene);

  final bool dark;
  final EntryScene scene;

  @override
  void paint(Canvas canvas, Size size) {
    final unit = (size.width / 390).clamp(.58, 1.55);
    final sun = Offset(size.width * .846, size.height * .13);
    canvas.drawCircle(sun, 54 * unit, Paint()..color = const Color(0x52ffe27a));
    canvas.drawCircle(sun, 38 * unit, Paint()..color = const Color(0xffffe27a));
    final cloud = Paint()
      ..color = dark ? const Color(0xb9e8f5ff) : Colors.white;
    void puff(double x, double y, double rx, double ry) {
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(size.width * x, size.height * y),
          width: rx * 2 * unit,
          height: ry * 2 * unit,
        ),
        cloud,
      );
    }

    puff(.18, .143, 44, 16);
    puff(.245, .127, 28, 18);
    puff(.64, .235, 34, 12);
    puff(.69, .225, 20, 12);
    canvas.save();
    canvas.scale(size.width, size.height);
    final near = scene == EntryScene.map ? .78 : .71;
    final distant = Path()
      ..moveTo(0, near - .045)
      ..quadraticBezierTo(.27, near - .105, .52, near - .058)
      ..quadraticBezierTo(.78, near - .017, 1, near - .082)
      ..lineTo(1, 1)
      ..lineTo(0, 1)
      ..close();
    final foreground = Path()
      ..moveTo(0, near)
      ..quadraticBezierTo(.34, near - .045, .67, near - .009)
      ..quadraticBezierTo(.87, near + .021, 1, near - .025)
      ..lineTo(1, 1)
      ..lineTo(0, 1)
      ..close();
    canvas.drawPath(
      distant,
      Paint()..color = dark ? const Color(0xff2e5862) : const Color(0xffbdefd8),
    );
    canvas.drawPath(
      foreground,
      Paint()..color = dark ? const Color(0xff274b51) : const Color(0xff9fe3c4),
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(_EntryLandscape oldDelegate) =>
      dark != oldDelegate.dark || scene != oldDelegate.scene;
}

class EntrySpeech extends StatelessWidget {
  const EntrySpeech({super.key, required this.palette, required this.child});
  final EntryTheme palette;
  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: palette.surface,
      borderRadius: const BorderRadiusDirectional.only(
        topStart: Radius.circular(26),
        topEnd: Radius.circular(26),
        bottomStart: Radius.circular(26),
        bottomEnd: Radius.circular(8),
      ),
      boxShadow: [BoxShadow(color: palette.shadow, offset: const Offset(0, 5))],
    ),
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      child: child,
    ),
  );
}

class EntryChoiceGrid extends StatelessWidget {
  const EntryChoiceGrid({super.key, required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, bounds) {
      const spacing = 12.0;
      final twoColumns =
          bounds.maxWidth > 255 &&
          MediaQuery.textScalerOf(context).scale(16) < 27;
      final width = twoColumns
          ? (bounds.maxWidth - spacing) / 2
          : bounds.maxWidth;
      return Wrap(
        spacing: spacing,
        runSpacing: 13,
        children: [
          for (final child in children) SizedBox(width: width, child: child),
        ],
      );
    },
  );
}

class EntryChoiceTile extends StatelessWidget {
  const EntryChoiceTile({
    super.key,
    required this.label,
    required this.icon,
    required this.accent,
    required this.selected,
    required this.onSelected,
  });

  final String label;
  final IconData icon;
  final Color accent;
  final bool selected;
  final ValueChanged<bool> onSelected;

  @override
  Widget build(BuildContext context) {
    final corners = BorderRadius.circular(22);
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: corners,
        boxShadow: const [
          BoxShadow(color: Color(0xffebd7c4), offset: Offset(0, 4)),
        ],
      ),
      child: FilterChip(
        avatar: CircleAvatar(
          backgroundColor: accent,
          foregroundColor: EntryTheme.navy,
          child: Icon(icon, size: 17),
        ),
        label: SizedBox(
          width: double.infinity,
          child: Text(
            label,
            style: const TextStyle(
              fontFamily: 'BalooBhaijaan2',
              fontSize: 15,
              fontWeight: FontWeight.w700,
              color: EntryTheme.navy,
            ),
          ),
        ),
        selected: selected,
        backgroundColor: Colors.white,
        selectedColor: const Color(0xffd6f5e6),
        padding: const EdgeInsets.all(10),
        shape: RoundedRectangleBorder(borderRadius: corners),
        side: BorderSide(
          color: selected ? const Color(0xff168a7c) : const Color(0xfff1dfd6),
          width: selected ? 2 : 1,
        ),
        onSelected: onSelected,
      ),
    );
  }
}

class EntryRaisedButton extends StatelessWidget {
  const EntryRaisedButton({
    super.key,
    required this.onPressed,
    required this.child,
    this.color = EntryTheme.orange,
    this.depth = EntryTheme.orangeDepth,
  });

  final VoidCallback? onPressed;
  final Widget child;
  final Color color, depth;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 6),
    child: DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        boxShadow: [
          if (onPressed != null)
            BoxShadow(color: depth, offset: const Offset(0, 6)),
        ],
      ),
      child: FilledButton(
        style: FilledButton.styleFrom(
          backgroundColor: color,
          foregroundColor: EntryTheme.navy,
          minimumSize: const Size(0, 59),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(24),
          ),
        ),
        onPressed: onPressed,
        child: child,
      ),
    ),
  );
}

class EntryRoundControl extends StatelessWidget {
  const EntryRoundControl({
    super.key,
    required this.palette,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  final EntryTheme palette;
  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      borderRadius: BorderRadius.circular(16),
      boxShadow: [BoxShadow(color: palette.shadow, offset: const Offset(0, 4))],
    ),
    child: IconButton(
      tooltip: tooltip,
      onPressed: onPressed,
      icon: Icon(icon),
      style: IconButton.styleFrom(
        minimumSize: const Size.square(48),
        backgroundColor: palette.surface,
        foregroundColor: palette.ink,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      ),
    ),
  );
}

class EntryWordmark extends StatelessWidget {
  const EntryWordmark({super.key, required this.palette, this.large = false});

  final EntryTheme palette;
  final bool large;

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'لَبِنة، LABNA',
    excludeSemantics: true,
    child: Text('لَبِنة', style: palette.heading(large ? 60 : 33)),
  );
}
