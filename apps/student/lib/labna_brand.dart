import 'package:flutter/widgets.dart';

const labnaName = 'لَبِنة';
const labnaEnglishName = 'LABNA';

class LabnaWordmark extends StatelessWidget {
  const LabnaWordmark({super.key, this.width = 114});

  final double width;

  @override
  Widget build(BuildContext context) => Image.asset(
    'assets/labna-wordmark.png',
    width: width,
    semanticLabel: '$labnaName · $labnaEnglishName',
    filterQuality: FilterQuality.medium,
  );
}
