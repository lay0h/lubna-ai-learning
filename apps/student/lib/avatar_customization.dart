// Keep the customization controls on the app's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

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

const _channels = {
  AvatarColor.body: 'لون الجسم',
  AvatarColor.glow: 'لون الأجزاء الثانوية',
  AvatarColor.light: 'لون الإضاءة',
  AvatarColor.visor: 'لون الشاشة',
};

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

const _visorColors = <(String, String)>[
  ('بنفسجي ليلي', AvatarPreferences.defaultVisor),
  ('أسود', '#000000'),
  ('أبيض لؤلؤي', '#fff7ee'),
  ('لافندر', '#bca6f0'),
  ('وردي', '#f3a6c9'),
  ('أزرق', '#80bafb'),
  ('نعناعي', '#89e0c3'),
  ('أصفر', '#ffe38b'),
  ('برتقالي', '#ffa76e'),
  ('أزرق ليلي', '#233951'),
  ('وردي دخاني', '#56314b'),
  ('أخضر غامق', '#1b4845'),
  ('رمادي فحمي', '#303541'),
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

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final selected = widget.avatar.accessories;
    final limit = AvatarPreferences.accessoryLimit;
    final current = widget.avatar.color(channel);
    final palette = switch (channel) {
      AvatarColor.visor => _visorColors,
      AvatarColor.body => [
        ..._softColors,
        ('تركواز', '#75c9c3'),
        ('أزرق', '#7196e8'),
        ('مرجاني', '#ef858a'),
        ('رمادي داكن', '#545669'),
      ],
      _ => _softColors,
    };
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
            for (final entry in _channels.entries)
              ChoiceChip(
                label: Text(entry.value),
                selected: channel == entry.key,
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
                color: Color(int.parse('ff${hex.substring(1)}', radix: 16)),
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
                color: Color(0xffeee7fa),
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
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            for (final (id, name, icon) in _catalog)
              FilterChip(
                avatar: Icon(icon, size: 20),
                label: Text(name),
                selected: selected.contains(id),
                onSelected: (add) {
                  if (add && selected.length >= limit) {
                    setState(() => showLimit = true);
                    return;
                  }
                  setState(() => showLimit = false);
                  widget.onAccessory(id, add);
                },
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
                      ? const Color(0xff6453b4)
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
