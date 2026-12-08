// Keep the customization controls on the app's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'entry_theme.dart';
import 'student_profile.dart';

const _catalog = <(String, String, IconData)>[
  ('glasses', 'نظارة', Icons.visibility_outlined),
  ('crown', 'تاج', Icons.workspace_premium_outlined),
  ('antenna', 'أنتينا', Icons.sensors),
  ('bowtie', 'ربطة', Icons.checkroom_outlined),
  ('star', 'نجمة', Icons.star_outline),
  ('flower', 'زهرة', Icons.local_florist_outlined),
  ('heart', 'قلب', Icons.favorite_border),
  ('leaf', 'ورقة', Icons.eco_outlined),
  ('headband', 'طوق', Icons.headphones_outlined),
  ('moon', 'هلال', Icons.nightlight_outlined),
];

const _flowerChannels = {
  AvatarColor.light: 'الذهبي',
  AvatarColor.body: 'الجسم من فوق',
  AvatarColor.glow: 'الجسم من تحت',
  AvatarColor.visor: 'البتلات',
};

const _flowerOriginals = {
  AvatarColor.light: '#ffc55e',
  AvatarColor.body: '#cdebd5',
  AvatarColor.glow: '#66bcb6',
  AvatarColor.visor: '#79cfc8',
};

const _flowerAccents = [
  Color(0xffb7dafa),
  Color(0xffffdc7d),
  Color(0xffc7b7f8),
  Color(0xffffbda7),
  Color(0xfffbd881),
  Color(0xffffb1cb),
  Color(0xffffa9bc),
  Color(0xffa9e1bf),
  Color(0xffa5d9f0),
  Color(0xffd4c2fa),
];

const _softColors = <(String, String)>[
  ('أبيض', '#ffffff'),
  ('فضي', '#c7cdd6'),
  ('لافندر', '#c4b2ed'),
  ('وردي', '#f3b7c8'),
  ('خوخي', '#ffc9a0'),
  ('ليموني', '#ffe29a'),
  ('نعناعي', '#a6e1ce'),
  ('سماوي', '#b2d8f3'),
];

class AvatarCustomization extends StatefulWidget {
  const AvatarCustomization({
    super.key,
    required this.avatar,
    required this.onColor,
    required this.onAccessory,
    required this.onReset,
  });

  final AvatarPreferences avatar;
  final void Function(AvatarColor, String) onColor;
  final void Function(String, bool) onAccessory;
  final VoidCallback onReset;

  @override
  State<AvatarCustomization> createState() => _AvatarCustomizationState();
}

class _AvatarCustomizationState extends State<AvatarCustomization> {
  AvatarColor channel = AvatarColor.body;
  bool showLimit = false;

  Color swatchColor(AvatarColor part, String hex) {
    final display = hex == AvatarPreferences.defaultColors[part]
        ? _flowerOriginals[part]!
        : hex;
    return Color(int.parse('ff${display.substring(1)}', radix: 16));
  }

  void selectAccessory(String id, bool add) {
    if (add &&
        widget.avatar.accessories.length >= AvatarPreferences.accessoryLimit) {
      setState(() => showLimit = true);
      return;
    }
    setState(() => showLimit = false);
    widget.onAccessory(id, add);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final selected = widget.avatar.accessories;
    final limit = AvatarPreferences.accessoryLimit;
    final current = widget.avatar.color(channel);
    final original = AvatarPreferences.defaultColors[channel]!;
    final palette = <(String, String)>[
      ('اللون الأصلي', original),
      if (channel == AvatarColor.light) ...const [
        ('عسلي', '#f3ab48'),
        ('ذهبي فاتح', '#ffe38b'),
        ('خوخي', '#ffc9a0'),
        ('وردي لامع', '#f3a6c9'),
        ('سماوي لامع', '#80bafb'),
        ('فضي', '#c7cdd6'),
        ('لافندر', '#c4b2ed'),
      ] else ...[
        ..._softColors.where((item) => item.$2 != original),
        const ('لؤلؤي', '#fff7ee'),
        const ('تركواز', '#53bdb0'),
        const ('خوخي داكن', '#e58767'),
        const ('بنفسجي ناعم', '#9775d1'),
        if (channel == AvatarColor.visor) const ('أزرق ليلي', '#233951'),
      ],
    ];
    final savedColor = !palette.any((color) => color.$2 == current);
    final number = MaterialLocalizations.of(context).formatDecimal;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text('الألوان', style: theme.textTheme.titleMedium),
        ),
        const SizedBox(height: 10),
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            for (final entry in _flowerChannels.entries)
              ChoiceChip(
                avatar: CircleAvatar(
                  backgroundColor: swatchColor(
                    entry.key,
                    widget.avatar.color(entry.key),
                  ),
                ),
                label: Text(
                  entry.value,
                  style: const TextStyle(
                    fontFamily: 'BalooBhaijaan2',
                    color: EntryTheme.navy,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                selected: channel == entry.key,
                selectedColor: const Color(0xffd6f5e6),
                onSelected: (_) => setState(() => channel = entry.key),
              ),
          ],
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 9,
          runSpacing: 8,
          children: [
            for (final (name, hex) in [
              ...palette,
              if (savedColor) ('لونك المحفوظ', current),
            ])
              _Swatch(
                name: name,
                color: swatchColor(channel, hex),
                selected: hex == current,
                onTap: () => widget.onColor(channel, hex),
              ),
          ],
        ),
        const Padding(
          padding: EdgeInsets.symmetric(vertical: 12),
          child: Divider(color: Color(0xffeae2f3)),
        ),
        Wrap(
          spacing: 10,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Semantics(
              header: true,
              child: Text('الإكسسوارات', style: theme.textTheme.titleMedium),
            ),
            DecoratedBox(
              decoration: const ShapeDecoration(
                color: Color(0xffd6f5e6),
                shape: StadiumBorder(),
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 6,
                ),
                child: Semantics(
                  liveRegion: true,
                  child: Text('${number(selected.length)} من ${number(limit)}'),
                ),
              ),
            ),
          ],
        ),
        if (showLimit || selected.length > limit)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Semantics(
              liveRegion: true,
              child: Text(
                'يمكنك اختيار ٣ إكسسوارات فقط. أزل واحدًا لتختار غيره.',
                style: TextStyle(color: theme.colorScheme.error),
              ),
            ),
          ),
        const SizedBox(height: 10),
        EntryChoiceGrid(
          children: [
            for (final (index, (id, name, icon)) in _catalog.indexed)
              EntryChoiceTile(
                label: name,
                icon: icon,
                accent: _flowerAccents[index],
                selected: selected.contains(id),
                onSelected: (add) => selectAccessory(id, add),
              ),
          ],
        ),
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: TextButton.icon(
            onPressed: () {
              setState(() {
                channel = AvatarColor.body;
                showLimit = false;
              });
              widget.onReset();
            },
            icon: const Icon(Icons.refresh),
            label: const Text('إعادة ضبط'),
          ),
        ),
      ],
    );
  }
}

class _Swatch extends StatelessWidget {
  const _Swatch({
    required this.name,
    required this.color,
    required this.selected,
    required this.onTap,
  });

  final String name;
  final Color color;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    selected: selected,
    label: name,
    onTap: onTap,
    excludeSemantics: true,
    child: Tooltip(
      message: name,
      excludeFromSemantics: true,
      child: InkWell(
        onTap: onTap,
        customBorder: const CircleBorder(),
        child: SizedBox.square(
          dimension: 48,
          child: Padding(
            padding: const EdgeInsets.all(3),
            child: DecoratedBox(
              decoration: BoxDecoration(
                color: color,
                shape: BoxShape.circle,
                border: Border.all(
                  color: selected
                      ? const Color(0xff168a7c)
                      : const Color(0xffdbd4e5),
                  width: selected ? 3 : 1,
                ),
              ),
              child: selected
                  ? Icon(
                      Icons.check,
                      color: color.computeLuminance() > .4
                          ? const Color(0xff28233a)
                          : Colors.white,
                    )
                  : null,
            ),
          ),
        ),
      ),
    ),
  );
}
