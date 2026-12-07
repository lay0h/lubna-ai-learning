enum AvatarColor {
  body('body'),
  light('light'),
  glow('eye'),
  visor('visor');

  const AvatarColor(this.key);
  final String key;
}

class AvatarPreferences {
  AvatarPreferences()
    : _colors = {...defaultColors},
      accessories = {},
      fly = false;

  AvatarPreferences.copy(AvatarPreferences source)
    : _colors = {...source._colors},
      accessories = {...source.accessories},
      fly = source.fly;

  final Map<AvatarColor, String> _colors;
  final Set<String> accessories;
  bool fly;
  static const defaultVisor = '#252039';
  static const accessoryLimit = 3;
  static const defaultColors = {
    AvatarColor.body: '#ffffff',
    AvatarColor.light: '#ffffff',
    AvatarColor.glow: '#c7cdd6',
    AvatarColor.visor: defaultVisor,
  };

  String color(AvatarColor part) => _colors[part]!;
  void setColor(AvatarColor part, String value) => _colors[part] = value;

  Map<String, dynamic> toConfig() => {
    for (final entry in _colors.entries) entry.key.key: entry.value,
    'accessories': accessories.toList(),
    'fly': fly,
  };
}

class StudentProfile {
  StudentProfile() : avatar = AvatarPreferences(), interests = {};

  StudentProfile.copy(StudentProfile source)
    : avatar = AvatarPreferences.copy(source.avatar),
      interests = {...source.interests},
      preferredActivity = source.preferredActivity,
      onboardingComplete = source.onboardingComplete,
      version = source.version;

  AvatarPreferences avatar;
  final Set<String> interests;
  String? preferredActivity;
  bool onboardingComplete = false;
  int version = 1;
}
