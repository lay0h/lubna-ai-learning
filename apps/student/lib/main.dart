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
import 'entry_theme.dart';
import 'hybrid/hybrid_experience.dart';
import 'labna_brand.dart';
import 'learning/learning_experience.dart';
import 'learning/learning_gateway.dart';
import 'avatar.dart';
import 'avatar_customization.dart';
import 'mock_auth.dart';
import 'student_profile.dart';
import 'welcome_screen.dart';

void main() => runApp(const LubnaApp());
const ink = Color(0xff28233a),
    purple = Color(0xff6453b4),
    muted = Color(0xff777383);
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
  const LubnaApp({super.key, this.avatarBuilder, this.auth});
  final Widget Function(Map<String, dynamic>)? avatarBuilder;
  final AuthGateway? auth;
  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    title: '$labnaName · $labnaEnglishName',
    locale: const Locale('ar'),
    supportedLocales: const [Locale('ar'), Locale('en')],
    // ignore: deprecated_member_use
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    theme: ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(
        seedColor: purple,
      ).copyWith(primary: purple, secondaryContainer: const Color(0xffe9e2ff)),
      scaffoldBackgroundColor: Colors.transparent,
      textTheme: const TextTheme(
        headlineLarge: TextStyle(
          fontSize: 30,
          fontWeight: FontWeight.w800,
          color: ink,
          height: 1.4,
        ),
        bodyMedium: TextStyle(fontSize: 15, color: ink, height: 1.5),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: purple,
          foregroundColor: Colors.white,
          minimumSize: const Size(0, 56),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
          ),
        ),
      ),
      inputDecorationTheme: InputDecorationThemeData(
        filled: true,
        fillColor: const Color(0xfff5f2fa),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(18),
          borderSide: BorderSide.none,
        ),
      ),
    ),
    home: Entry(avatarBuilder: avatarBuilder, auth: auth),
  );
}

class Entry extends StatefulWidget {
  const Entry({super.key, this.avatarBuilder, this.auth});
  final Widget Function(Map<String, dynamic>)? avatarBuilder;
  final AuthGateway? auth;
  @override
  State<Entry> createState() => _EntryState();
}

class _EntryState extends State<Entry> with SingleTickerProviderStateMixin {
  late final gateway =
      widget.auth ??
      (kDebugMode && const bool.fromEnvironment('T01_USE_MOCK')
          ? MockAuth()
          : ApiAuth());
  static const unifiedJourney = bool.fromEnvironment('T03_HYBRID');
  static bool get localDemoPassword =>
      const bool.fromEnvironment('LABNA_LOCAL_DEMO_PASSWORDS') &&
      const String.fromEnvironment('T01_SCHOOL_SLUG') == 'synthetic' &&
      kIsWeb &&
      const {'127.0.0.1', '::1', 'localhost'}.contains(Uri.base.host);
  late final flow = AccessFlow(gateway, localDemoPassword: localDemoPassword);
  late final AppLifecycleListener lifecycle;
  Timer? expiryTimer;
  late final welcomeExit = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 440),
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
  bool? entryDark;

  EntryTheme get entryPalette => EntryTheme(
    entryDark ?? (MediaQuery.platformBrightnessOf(context) == Brightness.dark),
  );

  void toggleEntryTheme() => setState(() => entryDark = !entryPalette.dark);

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
    });
  }

  Future<void> signOut() async {
    await runAccess(() async {
      if (await flow.signOut() && mounted) {
        clearCredentials(clearUsername: true);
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
    child: FilledButton(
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
      border: Border.all(color: const Color(0xffeee9f6)),
      boxShadow: const [
        BoxShadow(
          color: Color(0x10523b8f),
          blurRadius: 24,
          offset: Offset(0, 8),
        ),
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
              : Semantics(liveRegion: true, child: Text(error)),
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
          title(
            page == AccessScreen.register ? 'حسابك الأول' : 'أهلًا بعودتك!',
            flow.role == AccessRole.teacher ? 'مساحة المعلم' : 'رحلتك تنتظرك.',
          ),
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
            card(
              Text(
                page == AccessScreen.register
                    ? 'رمز الفصل: ${MockAuth.classroomCode}'
                    : '${flow.role.name} / ${MockAuth.demoPassword}',
                textDirection: TextDirection.ltr,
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
    final editing = page == AccessScreen.editAvatar;
    if (page == AccessScreen.customize || editing) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title('خلّها على ذوقك!', 'اختر ألوان رفيقك وتفاصيله.'),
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
            onReset: () => updateAccess(flow.resetAvatar),
          ),
          gap(10),
          primary(
            editing ? 'حفظ' : 'التالي',
            flow.avatar.accessories.length > AvatarPreferences.accessoryLimit
                ? null
                : () => runAccess(flow.finishAvatar),
          ),
        ],
      );
    }
    if (page == AccessScreen.interests) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title(
            'وش الأشياء اللي تحبها؟',
            'اختر اهتماماتك، تقدر تختار أكثر من شيء.',
          ),
          chips(
            interests,
            liked,
            (v) => updateAccess(() => flow.toggleInterest(v)),
          ),
          gap(24),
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
      // Flight belongs to the presentation. The saved profile stays intact.
      'fly': false,
      'scene': scene,
      if (unifiedJourney && page == AccessScreen.activity && flow.loading)
        'action': 'jump',
      'reducedMotion': MediaQuery.disableAnimationsOf(context),
    };
  }

  Widget buildAvatar() {
    final config = avatarConfig();
    return widget.avatarBuilder?.call(config) ?? AvatarView(config: config);
  }

  Widget welcomeScreen() => WelcomeScreen(
    palette: entryPalette,
    onToggleTheme: toggleEntryTheme,
    avatar: buildAvatar(),
    scrollController: scroll,
    onStudent: leavingWelcome ? null : () => chooseRole(AccessRole.student),
    onTeacher: leavingWelcome ? null : () => chooseRole(AccessRole.teacher),
    studentSelected: pendingWelcomeRole == AccessRole.student,
    teacherSelected: pendingWelcomeRole == AccessRole.teacher,
    message: accessMessage,
    onRetry: verifySession,
  );

  Widget authenticationScreen() => EntryAuthScreen(
    palette: entryPalette,
    avatar: buildAvatar(),
    form: screenContent(),
    scrollController: scroll,
    onBack: back,
    onToggleTheme: toggleEntryTheme,
    companionMessage: flow.role == AccessRole.teacher
        ? 'أهلًا بك في مساحة المعلم.'
        : 'رحلتك معي تبدأ هنا!',
    message: accessMessage,
  );

  Widget stage(double height) {
    return Container(
      height: height,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topRight,
          end: Alignment.bottomLeft,
          colors: const [
            Color(0xff4a399e),
            Color(0xff7865c4),
            Color(0xffd0b4dc),
          ],
        ),
        borderRadius: BorderRadius.circular(34),
        boxShadow: const [
          BoxShadow(
            color: Color(0x24523b8f),
            blurRadius: 28,
            offset: Offset(0, 10),
          ),
        ],
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          const Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: Alignment(0, .15),
                  radius: .65,
                  colors: [Color(0x66fff0da), Color(0x00fff0da)],
                ),
              ),
            ),
          ),
          Column(
            children: [
              Expanded(child: buildAvatar()),
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Text(
                  'اسحب لتدوير لَبِنة',
                  style: TextStyle(color: ink, fontSize: 12),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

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
                      color: index < step ? purple : Colors.white,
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

  Widget customizationLayout(BoxConstraints bounds, int? step) {
    final wide = bounds.maxWidth >= 760;
    final preview = stage(
      wide
          ? (bounds.maxHeight - 130).clamp(155.0, 520.0)
          : (bounds.maxHeight * .29).clamp(100.0, 260.0),
    );
    final controls = SingleChildScrollView(
      controller: scroll,
      padding: const EdgeInsets.only(bottom: 12),
      child: card(content()),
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
      cvRequest: switch (gateway) { ApiAuth api => api.cvRequest, _ => null },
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
                : Container(
                    decoration: const BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topRight,
                        end: Alignment.bottomLeft,
                        colors: [
                          Color(0xffe4dafa),
                          Color(0xfffaf8fd),
                          Color(0xffffeae1),
                        ],
                      ),
                    ),
                    child: SafeArea(
                      child: LayoutBuilder(
                        builder: (context, c) {
                          final wide = c.maxWidth >= 760;
                          final step = flow.onboardingStep;
                          if (isCustomizing) {
                            return customizationLayout(c, step);
                          }
                          final hasStage =
                              page != AccessScreen.teacher &&
                              page != AccessScreen.sessionExpired &&
                              page != AccessScreen.accessDenied;
                          return Center(
                            child: ConstrainedBox(
                              constraints: const BoxConstraints(maxWidth: 1120),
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
