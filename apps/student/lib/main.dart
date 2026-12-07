import 'dart:async';

// Keep the prototype on Flutter's bundled Material implementation.
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'access_flow.dart';
import 'api_auth.dart';
import 'auth.dart';
import 'entry_auth_screen.dart';
import 'entry_mascot.dart';
import 'entry_theme.dart';
import 'hybrid/hybrid_experience.dart';
import 'labna_brand.dart';
import 'learning/learning_experience.dart';
import 'learning/learning_gateway.dart';
import 'avatar_customization.dart';
import 'mock_auth.dart';
import 'student_profile.dart';
import 'welcome_screen.dart';

void main() => runApp(const LubnaApp());
const ink = EntryTheme.navy,
    purple = Color(0xff16756c),
    muted = EntryTheme.mutedInk;
const interests = <(String, IconData)>[
  ('الرسم والتصميم', Icons.palette_outlined),
  ('العلوم والتجارب', Icons.science_outlined),
  ('الحيوانات والطبيعة', Icons.pets_outlined),
  ('الفضاء', Icons.rocket_launch_outlined),
  ('الروبوتات', Icons.smart_toy_outlined),
  ('القصص', Icons.auto_stories_outlined),
  ('الرياضة', Icons.sports_basketball_outlined),
  ('الألغاز', Icons.extension_outlined),
];
const styles = <(String, IconData)>[
  ('أحب أجرب بنفسي', Icons.science_outlined),
  ('أحب أشوف الصور', Icons.image_outlined),
  ('أحب أسمع القصص', Icons.headphones_outlined),
  ('أحب أحل التحديات', Icons.extension_outlined),
];

class LubnaApp extends StatelessWidget {
  const LubnaApp({
    super.key,
    this.avatarBuilder,
    this.auth,
    this.initialRole,
    this.onReturnToWelcome,
  });
  final Widget Function(Map<String, dynamic>)? avatarBuilder;
  final AuthGateway? auth;
  final AccessRole? initialRole;
  final VoidCallback? onReturnToWelcome;
  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    title: '$labnaName · $labnaEnglishName',
    locale: const Locale('ar'),
    supportedLocales: const [Locale('ar'), Locale('en')],
    // ignore: deprecated_member_use
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    theme: const EntryTheme(false).data,
    home: Entry(
      avatarBuilder: avatarBuilder,
      auth: auth,
      initialRole: initialRole,
      onReturnToWelcome: onReturnToWelcome,
    ),
  );
}

class Entry extends StatefulWidget {
  const Entry({
    super.key,
    this.avatarBuilder,
    this.auth,
    this.initialRole,
    this.onReturnToWelcome,
  });
  final Widget Function(Map<String, dynamic>)? avatarBuilder;
  final AuthGateway? auth;
  final AccessRole? initialRole;
  final VoidCallback? onReturnToWelcome;
  @override
  State<Entry> createState() => _EntryState();
}

class _EntryState extends State<Entry> with SingleTickerProviderStateMixin {
  late final gateway =
      widget.auth ??
      (kDebugMode && const bool.fromEnvironment('T01_USE_MOCK')
          ? MockAuth()
          : ApiAuth());
  static const fullJourneyPreview = bool.fromEnvironment(
    'LABNA_FULL_JOURNEY_PREVIEW',
  );
  static bool get unifiedJourney =>
      fullJourneyPreview || const bool.fromEnvironment('T03_HYBRID');
  static bool get localDemoPassword =>
      (fullJourneyPreview ||
          const bool.fromEnvironment('LABNA_LOCAL_DEMO_PASSWORDS')) &&
      const String.fromEnvironment('T01_SCHOOL_SLUG') == 'synthetic' &&
      kIsWeb &&
      const {'127.0.0.1', '::1', 'localhost'}.contains(Uri.base.host);
  late final flow = AccessFlow(gateway, localDemoPassword: localDemoPassword);
  late final AppLifecycleListener lifecycle;
  Timer? expiryTimer;
  late final welcomeExit = AnimationController(
    vsync: this,
    duration: EntryTheme.exit,
  );
  AccessRole? pendingWelcomeRole;
  bool get leavingWelcome => pendingWelcomeRole != null;
  bool hasWelcomed = false;
  bool sideEntrance = false;
  bool learningOpen = false;
  final scroll = ScrollController();
  final user = TextEditingController();
  final password = TextEditingController();
  final code = TextEditingController();
  final focus = {for (final field in AuthField.values) field: FocusNode()};
  bool showPassword = false;
  bool? _entryDark;
  double flowerRotation = 0;
  bool get morningPreview => widget.initialRole != null;
  EntryTheme get entryPalette => EntryTheme(
    !morningPreview &&
        (_entryDark ??
            MediaQuery.platformBrightnessOf(context) == Brightness.dark),
  );
  void toggleEntryTheme() => setState(() => _entryDark = !entryPalette.dark);

  AccessScreen get page => flow.screen;
  Set<String> get liked => flow.profile?.interests ?? const {};
  String? get preference => flow.profile?.preferredActivity;

  String? errorMessage(AuthField field) => switch (flow.errors[field]) {
    AuthError.requiredUsername => 'أدخل اسم المستخدم.',
    AuthError.requiredPassword => 'أدخل كلمة المرور.',
    AuthError.requiredClassroomCode => 'أدخل رمز الفصل.',
    AuthError.weakPassword =>
      localDemoPassword
          ? 'اكتب ٦ أحرف أو أرقام على الأقل.'
          : 'اختر كلمة مرور أطول.',
    AuthError.invalidClassCode => 'رمز الفصل غير صحيح.',
    AuthError.duplicateUser => 'اسم المستخدم مستخدم.',
    AuthError.invalidCredentials =>
      flow.isMock
          ? 'تحقق من بيانات الدخول التجريبية.'
          : 'تحقق من اسم المستخدم وكلمة المرور.',
    AuthError.invalidUsername =>
      'استخدم حروفًا أو أرقامًا أو النقطة أو الشرطة أو الشرطة السفلية.',
    AuthError.invalidField => 'تحقق من القيمة المدخلة.',
    null => null,
  };

  @override
  void initState() {
    super.initState();
    if (fullJourneyPreview &&
        (!kDebugMode ||
            !kIsWeb ||
            const String.fromEnvironment('T01_SCHOOL_SLUG') !=
                'synthetic-preview' ||
            !const {'127.0.0.1', '::1', 'localhost'}.contains(Uri.base.host))) {
      throw UnsupportedError(
        'Full Journey Preview is restricted to a debug build, the synthetic-preview school, and loopback host.',
      );
    }
    if (widget.initialRole case final role?) {
      flow.chooseRole(role);
      hasWelcomed = true;
      sideEntrance = true;
    }
    lifecycle = AppLifecycleListener(
      onResume: () {
        if (gateway.session != null) verifySession();
      },
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) verifySession();
    });
  }

  @override
  void dispose() {
    lifecycle.dispose();
    welcomeExit.dispose();
    expiryTimer?.cancel();
    if (widget.auth == null) {
      if (gateway case final ApiAuth api) api.close();
    }
    for (final node in focus.values) {
      node.dispose();
    }
    scroll.dispose();
    user.dispose();
    password.dispose();
    code.dispose();
    super.dispose();
  }

  void resetViewport() {
    FocusScope.of(context).unfocus();
    if (scroll.hasClients) scroll.jumpTo(0);
  }

  void navigate(VoidCallback action) {
    resetViewport();
    updateAccess(action);
    scheduleExpiry();
  }

  void updateAccess(VoidCallback action) {
    if (!flow.loading) setState(action);
  }

  Future<void> runAccess(Future<void> Function() action) async {
    if (!mounted || flow.loading) return;
    final previous = page;
    final result = action();
    setState(() {});
    await result;
    if (!mounted) return;
    setState(() {
      if (page != previous) {
        resetViewport();
        learningOpen =
            page == AccessScreen.studentHome &&
            previous != AccessScreen.editAvatar &&
            gateway is ApiAuth;
      }
      if (page == AccessScreen.sessionExpired ||
          page == AccessScreen.accessDenied) {
        clearCredentials(clearUsername: true);
      }
    });
    scheduleExpiry();
  }

  void scheduleExpiry() {
    expiryTimer?.cancel();
    if (flow.timeUntilExpiry case final remaining?) {
      final delay = remaining <= Duration.zero
          ? const Duration(seconds: 5)
          : remaining;
      expiryTimer = Timer(delay, verifySession);
    }
  }

  void verifySession() {
    unawaited(runAccess(flow.refresh));
  }

  void clearCredentials({bool clearUsername = false}) {
    if (clearUsername) user.clear();
    password.clear();
    code.clear();
    showPassword = false;
  }

  Future<void> chooseRole(AccessRole role) async {
    if (leavingWelcome || flow.loading) return;
    final fromWelcome = page == AccessScreen.welcome;
    if (fromWelcome && !MediaQuery.disableAnimationsOf(context)) {
      setState(() => pendingWelcomeRole = role);
      try {
        await welcomeExit.forward(from: 0).orCancel;
      } on TickerCanceled {
        return;
      }
      if (!mounted) return;
      setState(() => pendingWelcomeRole = null);
      if (page != AccessScreen.welcome || flow.loading) return;
    }
    navigate(() {
      hasWelcomed = hasWelcomed || fromWelcome;
      sideEntrance = fromWelcome;
      clearCredentials(clearUsername: true);
      flow.chooseRole(role);
    });
  }

  void toggleRegistration() {
    navigate(() {
      clearCredentials();
      sideEntrance = false;
      flow.toggleRegistration();
    });
  }

  Future<void> submit() async {
    if (flow.loading) return;
    FocusScope.of(context).unfocus();
    final result = flow.submit(user.text, password.text, code.text);
    setState(() {});
    final success = await result;
    if (!mounted) return;
    setState(() {
      if (success) {
        resetViewport();
        clearCredentials();
        learningOpen = page == AccessScreen.studentHome && gateway is ApiAuth;
      }
    });
    scheduleExpiry();
    if (flow.errors.isNotEmpty) {
      final node = focus[flow.errors.keys.first]!;
      node.requestFocus();
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final target = node.context;
        if (mounted && target != null && node.hasFocus) {
          Scrollable.ensureVisible(target);
        }
      });
    }
  }

  Future<void> back() async {
    if (!flow.canGoBack) return;
    await runAccess(() async {
      await flow.back();
      if (!mounted) return;
      if (page == AccessScreen.welcome || page == AccessScreen.signIn) {
        clearCredentials(clearUsername: page == AccessScreen.welcome);
      }
      if (page == AccessScreen.welcome) widget.onReturnToWelcome?.call();
    });
  }

  Future<void> signOut() async {
    await runAccess(() async {
      if (await flow.signOut() && mounted) {
        clearCredentials(clearUsername: true);
        widget.onReturnToWelcome?.call();
      }
    });
  }

  Widget gap([double n = 16]) => SizedBox(height: n);
  Widget title(String s, String detail) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(s, style: Theme.of(context).textTheme.headlineLarge),
      gap(6),
      Text(
        detail,
        style: const TextStyle(color: muted, fontSize: 15, height: 1.6),
      ),
      gap(22),
    ],
  );
  Widget primary(String text, VoidCallback? f) => SizedBox(
    width: double.infinity,
    child: EntryRaisedButton(
      onPressed: flow.loading ? null : f,
      child: Text(
        text,
        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
      ),
    ),
  );
  Widget card(Widget child, {Color color = Colors.white}) => Container(
    padding: const EdgeInsets.all(20),
    decoration: BoxDecoration(
      color: color,
      borderRadius: BorderRadius.circular(28),
      border: Border.all(color: const Color(0xffe7eff3)),
      boxShadow: const [
        BoxShadow(color: Color(0xffbfd9e6), offset: Offset(0, 5)),
      ],
    ),
    child: child,
  );
  Widget field(
    AuthField field,
    String label,
    TextEditingController controller,
  ) {
    final secret = field == AuthField.password;
    final error = errorMessage(field);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextField(
        controller: controller,
        focusNode: focus[field],
        enabled: !flow.loading,
        obscureText: secret && !showPassword,
        autocorrect: false,
        enableSuggestions: !secret,
        onChanged: (_) => setState(() => flow.fieldChanged(field)),
        decoration: InputDecoration(
          labelText: label,
          error: error == null
              ? null
              : Semantics(
                  liveRegion: true,
                  child: Text(
                    error,
                    style: TextStyle(color: entryPalette.error),
                  ),
                ),
          suffixIcon: secret
              ? IconButton(
                  tooltip: showPassword
                      ? 'إخفاء كلمة المرور'
                      : 'إظهار كلمة المرور',
                  onPressed: flow.loading
                      ? null
                      : () => setState(() => showPassword = !showPassword),
                  icon: Icon(
                    showPassword
                        ? Icons.visibility_off_outlined
                        : Icons.visibility_outlined,
                  ),
                )
              : null,
        ),
      ),
    );
  }

  Widget chips(
    List<(String, IconData)> values,
    Set<String> checked,
    void Function(String) select,
  ) => Wrap(
    spacing: 10,
    runSpacing: 10,
    children: values
        .map(
          (v) => FilterChip(
            label: Text(v.$1),
            avatar: Icon(v.$2, size: 20),
            selected: checked.contains(v.$1),
            onSelected: (_) => select(v.$1),
            padding: const EdgeInsets.symmetric(vertical: 13, horizontal: 10),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(18),
            ),
          ),
        )
        .toList(),
  );
  Widget interestGrid() {
    const accents = [
      EntryTheme.coral,
      EntryTheme.mint,
      Color(0xff68c8a1),
      EntryTheme.lavender,
      Color(0xff3ba4f5),
      Color(0xffff9ec1),
      EntryTheme.sunshine,
      EntryTheme.orange,
    ];
    return EntryChoiceGrid(
      children: [
        for (final (index, (label, icon)) in interests.indexed)
          EntryChoiceTile(
            label: label,
            icon: icon,
            accent: accents[index],
            selected: liked.contains(label),
            onSelected: (_) => updateAccess(() => flow.toggleInterest(label)),
          ),
      ],
    );
  }

  String? get accessMessage =>
      flow.actionError ??
      (flow.connectionError ? 'تعذّر الاتصال. حاول مرة أخرى.' : null);

  Widget content() {
    final message = accessMessage;
    if (message == null) return screenContent();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(message, style: const TextStyle(color: Colors.red)),
        ),
        gap(8),
        screenContent(),
      ],
    );
  }

  Widget screenContent() {
    if (page == AccessScreen.signIn || page == AccessScreen.register) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            header: true,
            child: Text(switch ((page, morningPreview, flow.role)) {
              (AccessScreen.register, _, _) => 'حسابك الأول',
              (_, true, AccessRole.student) => 'دخول الطالب',
              (_, true, AccessRole.teacher) => 'دخول المعلم',
              _ => 'أهلًا بعودتك!',
            }, style: entryPalette.heading(36)),
          ),
          if (!morningPreview && flow.role == AccessRole.teacher) ...[
            gap(4),
            Text('مساحة المعلم', style: TextStyle(color: entryPalette.muted)),
          ],
          gap(18),
          field(AuthField.username, 'اسم المستخدم', user),
          field(AuthField.password, 'كلمة المرور', password),
          if (page == AccessScreen.register)
            field(AuthField.classroomCode, 'رمز الفصل', code),
          gap(8),
          primary(
            flow.loading
                ? 'جارٍ التحقق…'
                : flow.connectionError
                ? 'إعادة المحاولة'
                : page == AccessScreen.register
                ? 'إنشاء حساب'
                : 'تسجيل الدخول',
            flow.loading ? null : submit,
          ),
          if (flow.loading)
            Semantics(
              liveRegion: true,
              child: const LinearProgressIndicator(
                semanticsLabel: 'جارٍ التحقق',
              ),
            ),
          if (flow.role == AccessRole.student)
            Center(
              child: TextButton(
                onPressed: flow.loading ? null : toggleRegistration,
                child: Text(
                  page == AccessScreen.register ? 'لدي حساب' : 'طالب جديد؟',
                ),
              ),
            ),
          if (flow.isMock) ...[
            gap(8),
            Center(
              child: Text(
                page == AccessScreen.register
                    ? 'رمز الفصل: ${MockAuth.classroomCode}'
                    : '${flow.role.name} / ${MockAuth.demoPassword}',
                textDirection: TextDirection.ltr,
                style: TextStyle(color: entryPalette.muted, fontSize: 13),
              ),
            ),
          ],
        ],
      );
    }
    if (page == AccessScreen.sessionExpired ||
        page == AccessScreen.accessDenied) {
      final expired = page == AccessScreen.sessionExpired;
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            liveRegion: true,
            child: title(
              expired ? 'انتهت جلستك' : 'لا يمكنك الوصول إلى هذا الفصل',
              'سجّل الدخول مرة أخرى للمتابعة.',
            ),
          ),
          primary('العودة إلى تسجيل الدخول', () => chooseRole(flow.role)),
        ],
      );
    }
    if (isCustomizing) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title('خلّها على ذوقك!', 'لوّن لَبِنة وجرّب الإكسسوارات.'),
          AvatarCustomization(
            avatar: flow.avatar,
            onColor: (channel, color) =>
                updateAccess(() => flow.avatar.setColor(channel, color)),
            onAccessory: (id, add) => updateAccess(() {
              if (add) {
                flow.avatar.accessories.add(id);
              } else {
                flow.avatar.accessories.remove(id);
              }
            }),
            onReset: () => updateAccess(() {
              flowerRotation = 0;
              flow.resetAvatar();
            }),
          ),
        ],
      );
    }
    if (page == AccessScreen.interests) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Flexible(
                flex: 2,
                child: SizedBox(height: 112, child: flowerAvatar()),
              ),
              const SizedBox(width: 5),
              Expanded(
                flex: 4,
                child: EntrySpeech(
                  palette: const EntryTheme(false),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        morningPreview ? 'وش تحب؟' : 'وش الأشياء اللي تحبها؟',
                        style: const EntryTheme(false).heading(26),
                      ),
                      const Text('اختر اهتماماتك، تقدر تختار أكثر من شيء.'),
                    ],
                  ),
                ),
              ),
            ],
          ),
          gap(18),
          interestGrid(),
          gap(22),
          primary(
            'التالي',
            liked.isEmpty ? null : () => navigate(flow.finishInterests),
          ),
          Center(
            child: TextButton(
              onPressed: () => navigate(() => flow.finishInterests(skip: true)),
              child: const Text('تخطي'),
            ),
          ),
        ],
      );
    }
    if (page == AccessScreen.activity) {
      if (unifiedJourney) {
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            title('عالمك جاهز!', 'لَبِنة جاهزة تبدأ المغامرة معك.'),
            gap(24),
            primary(
              flow.loading ? 'لحظة وننطلق…' : 'ادخل إلى عالمي',
              flow.loading ? null : () => runAccess(flow.finishOnboarding),
            ),
          ],
        );
      }
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title('وش تحب تسوي في التعلّم؟', 'اختر النشاط اللي تستمتع فيه أكثر.'),
          chips(styles, {
            ?preference,
          }, (v) => updateAccess(() => flow.selectActivity(v))),
          gap(24),
          primary(
            'ابدأ رحلتي',
            preference == null ? null : () => runAccess(flow.finishOnboarding),
          ),
          Center(
            child: TextButton(
              onPressed: flow.loading
                  ? null
                  : () => runAccess(() => flow.finishOnboarding(skip: true)),
              child: const Text('تخطي'),
            ),
          ),
        ],
      );
    }
    if (page == AccessScreen.teacher) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title('أهلًا معلمنا', 'اختر الفصل الذي تريد الوصول إليه.'),
          card(
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'الفصول المتاحة',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 22),
                ),
                gap(8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final classroom in flow.classrooms)
                      ChoiceChip(
                        label: Text(classroom.name),
                        selected: classroom.id == flow.classroomId,
                        onSelected:
                            flow.loading || classroom.id == flow.classroomId
                            ? null
                            : (_) => runAccess(
                                () => flow.switchClassroom(classroom.id),
                              ),
                      ),
                  ],
                ),
              ],
            ),
          ),
          gap(),
          primary('خروج', signOut),
        ],
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        title(
          'يلا يا ${flow.username}!',
          'رفيقك جاهز، وأول محطة هي اكتشاف الذكاء الاصطناعي.',
        ),
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              colors: [Color(0xff433493), Color(0xff705bc9)],
            ),
            borderRadius: BorderRadius.circular(24),
          ),
          child: Row(
            children: [
              const CircleAvatar(
                backgroundColor: Color(0x29ffffff),
                foregroundColor: Colors.white,
                child: Icon(Icons.auto_awesome),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'اكتشف الذكاء الاصطناعي',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    TextButton(
                      style: TextButton.styleFrom(
                        foregroundColor: Colors.white,
                      ),
                      onPressed: () => setState(() => learningOpen = true),
                      child: const Text('افتح خريطة العوالم'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        gap(),
        if (liked.isNotEmpty) Text('اهتماماتك: ${liked.join('، ')}'),
        if (preference != null) Text('نشاطك المفضل: $preference'),
        gap(),
        primary(
          'تعديل رفيقي',
          () => navigate(() {
            flow.beginAvatarEdit();
          }),
        ),
        TextButton(onPressed: signOut, child: const Text('تسجيل الخروج')),
      ],
    );
  }

  Map<String, dynamic> avatarConfig() {
    final scene = switch (page) {
      AccessScreen.welcome when leavingWelcome => 'exit',
      AccessScreen.welcome when !hasWelcomed => 'welcome',
      AccessScreen.signIn when sideEntrance => 'side',
      AccessScreen.activity when unifiedJourney => 'side',
      _ => 'steady',
    };
    return {
      ...flow.avatar.toConfig(),
      'style': 'flower',
      // Flight belongs to the presentation. The saved profile stays intact.
      'fly': false,
      'scene': scene,
      if (unifiedJourney && page == AccessScreen.activity && flow.loading)
        'action': 'jump',
      'reducedMotion': MediaQuery.disableAnimationsOf(context),
    };
  }

  Widget buildAvatar() => flowerAvatar(interactive: true);

  Widget flowerAvatar({bool interactive = false}) {
    final config = {
      ...avatarConfig(),
      if (interactive) 'rotation': flowerRotation,
    };
    final model =
        widget.avatarBuilder?.call(config) ??
        EntryMascot(config: config, region: const Rect.fromLTWH(0, 0, 1, 1));
    if (!interactive) return model;
    return Semantics(
      label: 'معاينة لَبِنة ثلاثية الأبعاد',
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onHorizontalDragUpdate: (details) =>
            setState(() => flowerRotation -= details.delta.dx * .013),
        child: model,
      ),
    );
  }

  Widget buildEntryMascot(
    String scene, [
    ValueChanged<bool>? onStatus,
    Rect region = const Rect.fromLTWH(0, 0, 1, 1),
  ]) {
    final config = {
      ...avatarConfig(),
      'scene': scene,
      'region': [region.left, region.top, region.width, region.height],
    };
    return widget.avatarBuilder?.call(config) ??
        EntryMascot(config: config, region: region, onStatus: onStatus);
  }

  Widget welcomeScreen() => WelcomeScreen(
    palette: entryPalette,
    avatar: buildEntryMascot,
    scrollController: scroll,
    playIntroduction: !hasWelcomed && widget.avatarBuilder == null,
    fullCanvas: widget.avatarBuilder == null,
    initialRoleScene: hasWelcomed ? 'steady' : 'welcome',
    onToggleTheme: toggleEntryTheme,
    onStudent: leavingWelcome ? null : () => chooseRole(AccessRole.student),
    onTeacher: leavingWelcome ? null : () => chooseRole(AccessRole.teacher),
    studentSelected: pendingWelcomeRole == AccessRole.student,
    teacherSelected: pendingWelcomeRole == AccessRole.teacher,
    message: accessMessage,
    onRetry: verifySession,
  );

  Widget authenticationScreen() => EntryAuthScreen(
    palette: entryPalette,
    morningPreview: morningPreview,
    companionMessage: !morningPreview
        ? 'أهلًا! أنا لَبِنة'
        : page == AccessScreen.register
        ? 'عندك رمز الفصل؟'
        : 'أهلًا بعودتك!',
    avatar: buildEntryMascot(
      page == AccessScreen.signIn && sideEntrance ? 'side' : 'steady',
    ),
    form: screenContent(),
    scrollController: scroll,
    message: accessMessage,
    onBack: back,
    onToggleTheme: toggleEntryTheme,
  );

  Widget stage(double height) => Container(
    height: height,
    decoration: BoxDecoration(
      gradient: RadialGradient(
        center: const Alignment(0, -.40),
        radius: .89,
        colors: isCustomizing
            ? const [Colors.white, Color(0xfffff4ed), Color(0xffffdce9)]
            : const [Colors.white, Color(0xffd9f4ff), Color(0xffa9e4ff)],
        stops: const [0, .56, 1],
      ),
      borderRadius: BorderRadius.circular(34),
      boxShadow: [
        BoxShadow(
          color: isCustomizing
              ? const Color(0xffedc8c6)
              : const Color(0xff9ccfe0),
          offset: const Offset(0, 6),
        ),
      ],
    ),
    clipBehavior: Clip.antiAlias,
    child: Column(
      children: [
        Expanded(child: buildAvatar()),
        const Padding(
          padding: EdgeInsets.only(bottom: 12),
          child: Text(
            'رفيقك ثلاثي الأبعاد',
            style: TextStyle(color: ink, fontSize: 13),
          ),
        ),
      ],
    ),
  );

  Widget accessHeader(int? step) => Column(
    children: [
      Row(
        children: [
          const LabnaWordmark(),
          const Spacer(),
          if (step != null)
            Text(
              '$step / 3',
              textDirection: TextDirection.ltr,
              style: const TextStyle(
                color: purple,
                fontWeight: FontWeight.bold,
              ),
            ),
          if (flow.canGoBack)
            IconButton(
              style: IconButton.styleFrom(
                backgroundColor: const Color(0xbfffffff),
                foregroundColor: purple,
              ),
              onPressed: back,
              tooltip: 'رجوع',
              icon: const Icon(Icons.arrow_forward),
            ),
        ],
      ),
      if (step != null)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 12),
          child: ExcludeSemantics(
            child: Row(
              spacing: 6,
              children: List.generate(
                3,
                (index) => Expanded(
                  child: Container(
                    height: 6,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(8),
                      color: index + 1 == step
                          ? EntryTheme.orange
                          : index < step
                          ? EntryTheme.mint
                          : Colors.white,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
    ],
  );

  bool get isCustomizing =>
      page == AccessScreen.customize || page == AccessScreen.editAvatar;

  Widget avatarContinue() => primary(
    page == AccessScreen.editAvatar ? 'حفظ' : 'التالي',
    flow.avatar.accessories.length > AvatarPreferences.accessoryLimit
        ? null
        : () => runAccess(flow.finishAvatar),
  );

  Widget customizationLayout(BoxConstraints bounds, int? step) {
    final wide = bounds.maxWidth >= 760;
    final preview = stage(
      wide
          ? (bounds.maxHeight - 130).clamp(155.0, 520.0)
          : (bounds.maxHeight * .29).clamp(100.0, 260.0),
    );
    final scrollingControls = SingleChildScrollView(
      controller: scroll,
      padding: const EdgeInsets.only(bottom: 12),
      child: card(content()),
    );
    final controls = Column(
      children: [
        Expanded(child: scrollingControls),
        Padding(
          padding: const EdgeInsets.only(top: 8, bottom: 8),
          child: avatarContinue(),
        ),
      ],
    );

    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1120),
        child: Padding(
          padding: EdgeInsets.fromLTRB(wide ? 32 : 16, 8, wide ? 32 : 16, 0),
          child: Column(
            children: [
              accessHeader(step),
              gap(8),
              if (wide)
                Expanded(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: preview),
                      const SizedBox(width: 22),
                      Expanded(child: controls),
                    ],
                  ),
                )
              else ...[
                preview,
                gap(10),
                Expanded(child: controls),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget learningExperience() {
    final LearningRequest request = switch (gateway) {
      ApiAuth api => api.learningRequest,
      _ => previewWorlds,
    };
    void exit() => setState(() => learningOpen = false);
    void sessionRejected() {
      exit();
      verifySession();
    }

    if (!unifiedJourney ||
        !(kIsWeb ||
            defaultTargetPlatform == TargetPlatform.iOS ||
            defaultTargetPlatform == TargetPlatform.android)) {
      return LearningExperience(
        request: request,
        avatar: buildAvatar(),
        onExit: exit,
        onSessionRejected: sessionRejected,
      );
    }
    return HybridExperience(
      request: request,
      avatar: avatarConfig(),
      onExit: exit,
      onSessionRejected: sessionRejected,
    );
  }

  @override
  Widget build(BuildContext context) =>
      learningOpen && page == AccessScreen.studentHome
      ? learningExperience()
      : PopScope(
          canPop: page == AccessScreen.welcome,
          onPopInvokedWithResult: (didPop, _) {
            if (!didPop) back();
          },
          child: Scaffold(
            body: page == AccessScreen.welcome
                ? welcomeScreen()
                : page == AccessScreen.signIn || page == AccessScreen.register
                ? authenticationScreen()
                : EntryBackdrop(
                    palette: const EntryTheme(false),
                    scene:
                        isCustomizing ||
                            page == AccessScreen.interests ||
                            page == AccessScreen.activity
                        ? EntryScene.interests
                        : EntryScene.sky,
                    child: SafeArea(
                      child: LayoutBuilder(
                        builder: (context, c) {
                          final wide = c.maxWidth >= 760;
                          final step = flow.onboardingStep;
                          if (isCustomizing) {
                            return customizationLayout(c, step);
                          }
                          final interestsPage = page == AccessScreen.interests;
                          final hasStage =
                              !interestsPage &&
                              page != AccessScreen.teacher &&
                              page != AccessScreen.sessionExpired &&
                              page != AccessScreen.accessDenied;
                          return Center(
                            child: ConstrainedBox(
                              constraints: BoxConstraints(
                                maxWidth: interestsPage ? 650 : 1120,
                              ),
                              child: SingleChildScrollView(
                                controller: scroll,
                                padding: EdgeInsets.all(wide ? 32 : 20),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    accessHeader(step),
                                    gap(14),
                                    if (wide && hasStage)
                                      Row(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Expanded(child: stage(550)),
                                          const SizedBox(width: 28),
                                          Expanded(child: card(content())),
                                        ],
                                      )
                                    else
                                      Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.stretch,
                                        children: [
                                          if (hasStage) stage(210),
                                          gap(),
                                          if (interestsPage)
                                            content()
                                          else
                                            card(content()),
                                        ],
                                      ),
                                  ],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                  ),
          ),
        );
}
