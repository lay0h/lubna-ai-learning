import 'package:flutter/widgets.dart';

const labnaName = 'لَبِنة';
const labnaEnglishName = 'LABINA';

class LabnaWordmark extends StatelessWidget {
  const LabnaWordmark({super.key, this.width = 114});

  final double width;

  @override
  Widget build(BuildContext context) => Semantics(
    label: '$labnaName · $labnaEnglishName',
    image: true,
    child: ClipRect(
      child: SizedBox(
        width: width,
        height: width * .64,
        child: Transform.scale(
          scale: 1.26,
          alignment: const Alignment(.08, -.16),
          child: Image.asset(
            'assets/labina-logo-transparent.png',
            fit: BoxFit.cover,
            alignment: const Alignment(.08, -.16),
            excludeFromSemantics: true,
            filterQuality: FilterQuality.medium,
          ),
        ),
      ),
    ),
  );
}
