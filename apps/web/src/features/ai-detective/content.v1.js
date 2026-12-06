// T11 — AI Detective & Evidence: content.
// Case IDs match the ai_detective world in curriculum/grade-4 (T03).
//
// Design (see README):
// - Each case starts with a child's question and a fluent, confident answer from "the smart assistant".
//   Every sentence of that answer is a claim to investigate. Answers mix true, false and unsupported
//   sentences the way real AI answers do.
// - Claims are paraphrased, so students must reason rather than match words with a card.
// - Unsupported claims sound plausible (some are even true in real life): "unsupported" means
//   "our evidence does not decide it", not "false".
// - Verdict mixes differ between cases, so answers cannot be found by elimination.
// - The secret case cites sources that do not say what the assistant claims.
//
// Every claim is a PRE-AUTHORED teaching example written by the team; none was produced by a real AI.
// Texts are kept short for 9–10-year-olds: one-line cards, one-line rationales.
// Evidence cards are written in simple Arabic like a science-book page. Each one keeps to what its
// public reference page says (checked 2026-12-06). References are in English, for teachers.
// Arabic text is a first draft for teacher review.

const card = (id, title, text, sourceName, url) => ({ id, title, text, source: { name: sourceName, url, language: 'en' } });
const claim = (id, text, verdict, evidenceId, rationale) => ({ id, text, verdict, evidenceId, rationale });

export const content = {
  version: '1.2.0',
  title: 'عالم المحقق الذكي',
  intro: ['أهلًا أيها المحقق! المساعد الذكي يبدو واثقًا، لكنه <b>قد يخطئ</b>. افحص كلامه بالأدلة.'],
  aiLabel: 'مثال تعليمي كتبه فريق لُبنى، وليس من ذكاء اصطناعي حقيقي.',
  verdicts: [
    { id: 'supported', text: 'مدعوم', symbol: '✓', explain: 'توجد بطاقة تثبته.' },
    { id: 'incorrect', text: 'خاطئ', symbol: '✗', explain: 'توجد بطاقة تقول عكسه.' },
    { id: 'unsupported', text: 'غير مدعوم', symbol: '؟', explain: 'لا توجد بطاقة تحسمه. قد يكون صحيحًا، لكن لا دليل.' },
  ],
  noEvidence: { id: 'none', text: 'لا توجد بطاقة' },

  // Closing screen, shown after the secret case: one habit to keep, and one quick try (not scored).
  takeaway: {
    title: 'عادة المحقق',
    intro: 'قبل أن تصدّق أي مساعد ذكي، اسأل نفسك:',
    steps: [
      'هل يوجد دليل؟',
      'هل المصدر يقول ذلك فعلًا؟',
      'لم تجد دليلًا؟ لا تصدّق ولا تكذّب. اسأل معلّمك أو ابحث في مصدر موثوق.',
    ],
    practice: {
      prompt: 'قال لك المساعد الذكي: «أكل الجزر يجعلك ترى في الظلام». ماذا تفعل؟',
      options: [
        { id: 'believe', text: 'أصدّقه' },
        { id: 'check', text: 'أبحث عن دليل أو أسأل معلّمي' },
        { id: 'liar', text: 'أقول إنه كاذب' },
      ],
      correctOptionId: 'check',
      feedback: {
        correct: 'أحسنت! لا دليل أمامك، فتبحث قبل أن تحكم.',
        incorrect: 'تذكّر الخطوة 3: لا دليل؟ لا تصدّق ولا تكذّب.',
      },
    },
    closing: 'أنت الآن محقق ذكي!',
  },

  cases: [
    {
      id: 'underwater',
      activityId: 'ai-detective.underwater',
      objectiveId: 'AD-01',
      title: 'عالم البحار',
      blurb: 'هل الحوت سمكة؟',
      asker: 'سارة',
      question: 'هل الحوت سمكة؟',
      rubricVersion: 'ad-case-3',
      masteryThreshold: 7,
      evidence: [
        card('whales', 'الحيتان', 'الحيتان من الثدييات، وتتنفس الهواء برئتيها.',
          'NOAA: Marine mammals', 'https://www.noaa.gov/resource-collections/marine-mammals'),
        card('dolphins', 'الدلافين', 'الدلافين ليست أسماكًا، وتصعد إلى سطح الماء لتتنفس.',
          'NOAA Ocean Service: Are dolphins fish?', 'https://oceanservice.noaa.gov/facts/dolphin.html'),
        card('octopus', 'الأخطبوط', 'للأخطبوط ثلاثة قلوب، ويتنفس بالخياشيم.',
          'Britannica Kids: Octopus', 'https://kids.britannica.com/students/article/octopus/276161'),
      ],
      claims: [
        claim('whale-not-fish', 'الحوت ليس سمكة، بل من الثدييات.', 'supported', 'whales',
          'البطاقة تقول إن الحيتان من الثدييات.'),
        claim('whale-never-surfaces', 'ويبقى الحوت تحت الماء طوال حياته دون أن يتنفس الهواء.', 'incorrect', 'whales',
          'الحوت يتنفس الهواء برئتيه، فلا بد أن يصعد إلى السطح.'),
        claim('octopus-gills', 'أما الأخطبوط فيأخذ الأكسجين من الماء بخياشيمه.', 'supported', 'octopus',
          'البطاقة تقول إنه يتنفس بالخياشيم.'),
        claim('octopus-caves', 'والأخطبوط يحب العيش وحيدًا في الكهوف.', 'unsupported', null,
          'لا توجد بطاقة عن مكان عيش الأخطبوط.'),
      ],
    },
    {
      id: 'space',
      activityId: 'ai-detective.space',
      objectiveId: 'AD-01',
      title: 'عالم الفضاء',
      blurb: 'لماذا يضيء القمر؟',
      asker: 'خالد',
      question: 'لماذا يضيء القمر في الليل؟',
      rubricVersion: 'ad-case-3',
      masteryThreshold: 7,
      evidence: [
        card('moon', 'القمر', 'القمر لا يصنع ضوءه، بل يعكس ضوء الشمس.',
          'NASA Space Place: All About the Moon', 'https://spaceplace.nasa.gov/all-about-the-moon/'),
        card('sun', 'الشمس', 'الشمس نجم، وهي أقرب نجم إلينا.',
          'NASA Space Place: All About the Sun', 'https://spaceplace.nasa.gov/all-about-the-sun/'),
        card('earth', 'دوران الأرض', 'الأرض تدور حول نفسها، فيكون نصفها في نهار ونصفها في ليل.',
          "ESO Supernova: Earth's rotation", 'https://supernova.eso.org/exhibition/0203/?lang=en'),
      ],
      claims: [
        claim('moon-fire', 'يضيء القمر لأن في داخله نارًا.', 'incorrect', 'moon',
          'القمر يعكس ضوء الشمس، ولا نار فيه.'),
        claim('sun-planet', 'والشمس كوكب صغير.', 'incorrect', 'sun',
          'البطاقة تقول إن الشمس نجم، لا كوكب.'),
        claim('sun-other-half', 'وفي الليل تكون الشمس مشرقة على الجهة الأخرى من الأرض.', 'supported', 'earth',
          'حين نكون في ليل، يكون نصف الأرض الآخر في نهار.'),
        claim('moon-visit', 'وسيبني الناس بيوتًا على القمر قريبًا.', 'unsupported', null,
          'هذا توقّع، ولا توجد بطاقة عنه.'),
      ],
    },
    {
      id: 'animal-museum',
      activityId: 'ai-detective.animal-museum',
      objectiveId: 'AD-01',
      title: 'متحف الحيوانات',
      blurb: 'من يطير ومن لا يطير؟',
      asker: 'نورة',
      question: 'هل كل من له جناحان يطير؟',
      rubricVersion: 'ad-case-3',
      masteryThreshold: 7,
      evidence: [
        card('bats', 'الخفافيش', 'الخفاش ليس له ريش، لكنه يطير فعلًا.',
          'Britannica Kids: Bat', 'https://kids.britannica.com/kids/article/bat/352835'),
        card('ostrich', 'النعامة', 'النعامة طائر لا يطير، لكنها تجري بسرعة كبيرة.',
          "Smithsonian's National Zoo: Ostrich facts", 'https://nationalzoo.si.edu/animals/news/how-fast-ostrich-and-more-fun-facts'),
        card('squirrel', 'السنجاب الطائر', 'السنجاب الطائر لا يطير حقًّا، بل ينزلق في الهواء.',
          'U.S. National Park Service: How bats fly', 'https://www.nps.gov/subjects/bats/how-bats-fly.htm'),
      ],
      claims: [
        claim('all-birds-fly', 'كل الطيور تطير.', 'incorrect', 'ostrich',
          'النعامة طائر لا يطير.'),
        claim('bat-feathers', 'والخفاش مغطّى بالريش.', 'incorrect', 'bats',
          'البطاقة تقول إن الخفاش ليس له ريش.'),
        claim('squirrel-glides', 'والسنجاب الطائر لا يرفرف مثل العصفور.', 'supported', 'squirrel',
          'البطاقة تقول إنه ينزلق ولا يطير.'),
        claim('ostrich-egg', 'والنعامة تضع أكبر بيضة بين الطيور.', 'unsupported', null,
          'هذا صحيح في الواقع! لكن لا توجد بطاقة هنا عن البيض.'),
      ],
    },
    {
      id: 'science-lab',
      activityId: 'ai-detective.science-lab',
      objectiveId: 'AD-01',
      title: 'مختبر العلوم',
      blurb: 'متى يغلي الماء؟',
      asker: 'فيصل',
      question: 'متى يغلي الماء؟ ومتى يتجمّد؟',
      rubricVersion: 'ad-case-3',
      masteryThreshold: 7,
      evidence: [
        card('boil-sea', 'الغليان', 'عند سطح البحر يغلي الماء عند 100 درجة.',
          'USGS: Facts About Water', 'https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water'),
        card('boil-high', 'فوق الجبال', 'فوق الجبال يغلي الماء عند درجة أقل من 100.',
          'USGS: Facts About Water', 'https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water'),
        card('freeze', 'التجمّد', 'يتجمّد الماء عند صفر درجة، والملح يجعله يتجمّد عند درجة أقل.',
          'Britannica: Seawater, thermal properties', 'https://www.britannica.com/science/seawater/Thermal-properties'),
      ],
      claims: [
        claim('freeze-zero', 'يصير الماء ثلجًا عند صفر درجة.', 'supported', 'freeze',
          '«يصير ثلجًا» تعني «يتجمّد».'),
        claim('mountain-hotter', 'وعلى قمة الجبل يحتاج الماء إلى أكثر من 100 درجة ليغلي.', 'incorrect', 'boil-high',
          'البطاقة تقول العكس: أقل من 100.'),
        claim('salt-freezes-warmer', 'والماء المالح يتجمّد عند درجة أعلى من الصفر.', 'incorrect', 'freeze',
          'الملح يجعله يتجمّد عند درجة أقل، لا أعلى.'),
        claim('boiled-veg', 'والماء الساخن يغسل الخضار أفضل.', 'unsupported', null,
          'لا توجد بطاقة عن غسل الخضار.'),
      ],
    },
    {
      id: 'secret-case',
      activityId: 'ai-detective.secret-case',
      objectiveId: 'AD-02',
      title: 'القضية السرية',
      blurb: 'المساعد يذكر مصادر… هل يصدق؟',
      requires: ['underwater', 'space', 'animal-museum', 'science-lab'],
      asker: 'ريم',
      question: 'هل العنكبوت حشرة؟ وكيف يصنع النحل العسل؟',
      caseNote: 'انتبه: المساعد يذكر أسماء بطاقات. تأكد أنها تقول ذلك فعلًا!',
      rubricVersion: 'ad-secret-3',
      masteryThreshold: 7,
      evidence: [
        card('spiders', 'العناكب', 'العنكبوت ليس حشرة. له ثمانية أرجل، والحشرة لها ستة.',
          'Royal Ontario Museum: Spiders in our backyard', 'https://www.rom.on.ca/magazine/spiders-our-backyard'),
        card('honey-bees', 'نحل العسل', 'النحل يصنع العسل من رحيق الأزهار. وأنواع قليلة فقط من النحل تصنعه.',
          'Britannica: How is honey made?', 'https://www.britannica.com/science/How-Is-Honey-Made'),
        card('honey-water', 'تجفيف العسل', 'يرفرف النحل بأجنحته فوق العسل ليتبخّر منه الماء.',
          'Britannica: How is honey made?', 'https://www.britannica.com/science/How-Is-Honey-Made'),
      ],
      claims: [
        claim('spider-six-cited', 'بطاقة «العناكب» تقول: العنكبوت حشرة.', 'incorrect', 'spiders',
          'البطاقة تقول العكس! ذِكر المصدر لا يعني أنه يقول ذلك.'),
        claim('all-bees-cited', 'وبطاقة «نحل العسل» تقول: كل النحل يصنع العسل.', 'incorrect', 'honey-bees',
          'البطاقة تقول: أنواع قليلة فقط.'),
        claim('bees-fan', 'والنحل يستخدم أجنحته ليقلّل الماء في العسل.', 'supported', 'honey-water',
          'البطاقة تقول ذلك بكلمات أخرى.'),
        claim('bees-love-kids-cited', 'والنحل يصنع العسل لأنه يحب الأطفال، كما في بطاقة «نحل العسل».', 'unsupported', null,
          'البطاقة لا تقول هذا أبدًا، ولا توجد بطاقة أخرى عنه.'),
      ],
    },
  ],
};
