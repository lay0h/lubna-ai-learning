import 'package:flutter/foundation.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';

import 'labna_brand.dart';
import 'main.dart' show LubnaApp;

void main() {
  if (!kDebugMode) {
    throw UnsupportedError('Device Preview requires a debug build.');
  }
  runApp(const DevicePreview(app: LubnaApp()));
}

enum _Device {
  iPadPro(Size(1024, 1366), 26, 34),
  iPhone(Size(390, 844), 12, 46);

  const _Device(this.portraitSize, this.bezel, this.screenRadius);

  final Size portraitSize;
  final double bezel;
  final double screenRadius;
}

class DevicePreview extends StatefulWidget {
  const DevicePreview({
    super.key,
    required this.app,
    this.startWithPhone = false,
    this.startLandscape = false,
  });

  final Widget app;
  final bool startWithPhone;
  final bool startLandscape;

  @override
  State<DevicePreview> createState() => _DevicePreviewState();
}

class _DevicePreviewState extends State<DevicePreview> {
  late _Device _device = widget.startWithPhone
      ? _Device.iPhone
      : _Device.iPadPro;
  late Orientation _orientation = widget.startLandscape
      ? Orientation.landscape
      : Orientation.portrait;

  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    title: '$labnaEnglishName Device Preview',
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff6453b4)),
      scaffoldBackgroundColor: const Color(0xffeaeaf0),
    ),
    home: Scaffold(
      resizeToAvoidBottomInset: false,
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
              child: Wrap(
                alignment: WrapAlignment.center,
                spacing: 12,
                runSpacing: 4,
                children: [
                  SegmentedButton<_Device>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(
                        value: _Device.iPadPro,
                        label: Text('iPad Pro'),
                        icon: Icon(Icons.tablet_mac),
                      ),
                      ButtonSegment(
                        value: _Device.iPhone,
                        label: Text('iPhone'),
                        icon: Icon(Icons.phone_iphone),
                      ),
                    ],
                    selected: {_device},
                    onSelectionChanged: (value) =>
                        setState(() => _device = value.single),
                  ),
                  SegmentedButton<Orientation>(
                    showSelectedIcon: false,
                    segments: const [
                      ButtonSegment(
                        value: Orientation.portrait,
                        label: Text('Portrait'),
                      ),
                      ButtonSegment(
                        value: Orientation.landscape,
                        label: Text('Landscape'),
                      ),
                    ],
                    selected: {_orientation},
                    onSelectionChanged: (value) =>
                        setState(() => _orientation = value.single),
                  ),
                ],
              ),
            ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.all(18),
                child: Center(
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: _DeviceFrame(
                      device: _device,
                      orientation: _orientation,
                      child: widget.app,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class _DeviceFrame extends StatelessWidget {
  const _DeviceFrame({
    required this.device,
    required this.orientation,
    required this.child,
  });

  final _Device device;
  final Orientation orientation;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final portrait = orientation == Orientation.portrait;
    final phone = device == _Device.iPhone;
    final logicalSize = device.portraitSize;
    final screen = portrait ? logicalSize : logicalSize.flipped;
    final safeArea = switch ((phone, portrait)) {
      (true, true) => const EdgeInsets.only(top: 50, bottom: 34),
      (true, false) => const EdgeInsets.fromLTRB(50, 0, 50, 21),
      (false, _) => const EdgeInsets.only(top: 24, bottom: 20),
    };
    final frameRadius = device.screenRadius + device.bezel;

    return DecoratedBox(
      decoration: BoxDecoration(
        color: const Color(0xff111114),
        borderRadius: BorderRadius.circular(frameRadius),
        border: Border.all(color: const Color(0xff82848e), width: 2),
        boxShadow: const [
          BoxShadow(
            color: Color(0x450b1021),
            blurRadius: 38,
            offset: Offset(0, 16),
          ),
        ],
      ),
      child: Padding(
        padding: EdgeInsets.all(device.bezel),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(device.screenRadius),
          child: SizedBox.fromSize(
            size: screen,
            child: Stack(
              children: [
                Positioned.fill(
                  child: MediaQuery(
                    data: MediaQuery.of(context).copyWith(
                      size: screen,
                      devicePixelRatio: 2,
                      padding: safeArea,
                      viewPadding: safeArea,
                    ),
                    child: child,
                  ),
                ),
                if (phone)
                  Positioned.fill(
                    child: IgnorePointer(
                      child: Align(
                        alignment: portrait
                            ? Alignment.topCenter
                            : Alignment.centerLeft,
                        child: Padding(
                          padding: EdgeInsets.only(
                            top: portrait ? 10 : 0,
                            left: portrait ? 0 : 10,
                          ),
                          child: DecoratedBox(
                            decoration: BoxDecoration(
                              color: const Color(0xff101014),
                              borderRadius: BorderRadius.circular(18),
                            ),
                            child: SizedBox(
                              width: portrait ? 106 : 28,
                              height: portrait ? 28 : 106,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                const Positioned(
                  bottom: 7,
                  left: 0,
                  right: 0,
                  child: IgnorePointer(
                    child: Center(
                      child: SizedBox(
                        width: 120,
                        height: 5,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            color: Color(0x990e0e13),
                            borderRadius: BorderRadius.all(Radius.circular(3)),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
