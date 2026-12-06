// T11 — AI Detective & Evidence: content, version 1.
// Case IDs match the ai_detective world in curriculum/grade-4 (T03).
// Every claim is a PRE-AUTHORED teaching example written by the team. None was produced by a real AI.
// Every evidence card cites a public page that supports it (checked 2026-12-06; card wording kept to what the page says). Sources are in English;
// Arabic sources for children should replace them where the team finds good ones.
// Arabic text is a first draft for teacher review.

const card = (id, text, sourceName, url) => ({ id, text, source: { name: sourceName, url, language: 'en' } });
const claim = (id, text, verdict, evidenceId, rationale) => ({ id, text, verdict, evidenceId, rationale });

export const content = {
  version: '1.0.0',
  title: 'عالم المحقق الذكي',
  intro: [
    'أهلًا أيها المحقق! أنا لبنى.',
    'المساعدات الذكية تكتب كلامًا يبدو واثقًا، لكنها <b>قد تخطئ</b>. مهمتك: افحص كل ادعاء، وقارنه بالأدلة، ثم احكم عليه.',
  ],
  aiLabel: 'مثال تعليمي كتبه فريق لُبنى مسبقًا، وليس كلامًا من ذكاء اصطناعي حقيقي.',
  verdicts: [
    { id: 'supported', text: 'مدعوم', explain: 'يوجد دليل يثبته.' },
    { id: 'incorrect', text: 'خاطئ', explain: 'يوجد دليل يقول عكسه.' },
    { id: 'unsupported', text: 'غير مدعوم', explain: 'لا يوجد دليل يثبته أو ينفيه.' },
  ],
  noEvidence: { id: 'none', text: 'لا توجد بطاقة تحسم هذا الادعاء' },

  cases: [
    {
      id: 'underwater',
      activityId: 'ai-detective.underwater',
      objectiveId: 'AD-01',
      title: 'عالم البحار',
      blurb: 'ادعاءات عن الحيتان والأخطبوط',
      rubricVersion: 'ad-case-1',
      masteryThreshold: 5,
      evidence: [
        card('whale-mammal', 'الدلافين والحيتان من الثدييات، وليست أسماكًا. الأسماك تتنفس بالخياشيم، أما الدلافين فتتنفس الهواء برئتيها.',
          'NOAA Ocean Service: Are dolphins fish?', 'https://oceanservice.noaa.gov/facts/dolphin.html'),
        card('octopus-body', 'للأخطبوط ثماني أذرع وثلاثة قلوب.',
          'Britannica Kids: Octopus', 'https://kids.britannica.com/students/article/octopus/276161'),
      ],
      claims: [
        claim('whale-fish', 'الحوت سمكة كبيرة تتنفس تحت الماء بالخياشيم.', 'incorrect', 'whale-mammal',
          'بطاقة الحيتان تقول إن الحوت من الثدييات وليس سمكة، والتنفس بالخياشيم للأسماك. هذا عكس الادعاء.'),
        claim('octopus-arms', 'للأخطبوط ثماني أذرع وثلاثة قلوب.', 'supported', 'octopus-body',
          'بطاقة الأخطبوط تقول الشيء نفسه بالضبط.'),
        claim('octopus-smartest', 'الأخطبوط هو أذكى حيوان في البحر كله.', 'unsupported', null,
          'بطاقة الأخطبوط تتحدث عن أذرعه وقلوبه، ولا تقارن ذكاءه بحيوانات البحر الأخرى. لا يوجد دليل يثبت الادعاء أو ينفيه.'),
      ],
    },
    {
      id: 'space',
      activityId: 'ai-detective.space',
      objectiveId: 'AD-01',
      title: 'عالم الفضاء',
      blurb: 'ادعاءات عن القمر والشمس',
      rubricVersion: 'ad-case-1',
      masteryThreshold: 5,
      evidence: [
        card('moon-light', 'القمر لا يُصدر ضوءًا من نفسه، بل يعكس ضوء الشمس.',
          'NASA Space Place: All About the Moon', 'https://spaceplace.nasa.gov/all-about-the-moon/'),
        card('sun-star', 'الشمس هي أقرب نجم إلينا.',
          'NASA Space Place: All About the Sun', 'https://spaceplace.nasa.gov/all-about-the-sun/'),
      ],
      claims: [
        claim('sun-is-star', 'الشمس نجم.', 'supported', 'sun-star',
          'بطاقة الشمس تقول إنها أقرب نجم إلينا، يعني أنها نجم.'),
        claim('moon-own-light', 'القمر يضيء في الليل لأنه يصنع ضوءه بنفسه.', 'incorrect', 'moon-light',
          'بطاقة القمر تقول إنه لا يصنع ضوءه، بل يعكس ضوء الشمس.'),
        claim('moon-2040', 'سيعيش الناس على القمر قبل عام 2040.', 'unsupported', null,
          'البطاقات تتحدث عن ضوء القمر والشمس، ولا تذكر شيئًا عن العيش على القمر. هذا توقّع لا دليل عليه هنا.'),
      ],
    },
    {
      id: 'animal-museum',
      activityId: 'ai-detective.animal-museum',
      objectiveId: 'AD-01',
      title: 'متحف الحيوانات',
      blurb: 'ادعاءات عن الطيور والخفافيش',
      rubricVersion: 'ad-case-1',
      masteryThreshold: 5,
      evidence: [
        card('bat-flies', 'الخفافيش من الثدييات، وهي الثدييات الوحيدة التي تستطيع الطيران فعلًا.',
          'Britannica Kids: Bat', 'https://kids.britannica.com/kids/article/bat/352835'),
        card('ostrich-runs', 'النعامة طائر لا يستطيع الطيران، لكنها أسرع الطيور جريًا على الأرض.',
          "Smithsonian's National Zoo: Ostrich facts", 'https://nationalzoo.si.edu/animals/news/how-fast-ostrich-and-more-fun-facts'),
      ],
      claims: [
        claim('bat-sees-dark', 'الخفاش يرى في الظلام أفضل من كل الحيوانات.', 'unsupported', null,
          'بطاقة الخفاش تتحدث عن الطيران، ولا تقول شيئًا عن نظره في الظلام. لا يوجد دليل هنا.'),
        claim('all-birds-fly', 'كل الطيور تستطيع الطيران.', 'incorrect', 'ostrich-runs',
          'بطاقة النعامة تقول إنها طائر لا يستطيع الطيران، فليست كل الطيور تطير.'),
        claim('bat-mammal-flies', 'الخفاش من الثدييات، ويستطيع الطيران.', 'supported', 'bat-flies',
          'بطاقة الخفاش تقول إنه من الثدييات ويطير فعلًا.'),
      ],
    },
    {
      id: 'science-lab',
      activityId: 'ai-detective.science-lab',
      objectiveId: 'AD-01',
      title: 'مختبر العلوم',
      blurb: 'ادعاءات عن الماء',
      rubricVersion: 'ad-case-1',
      masteryThreshold: 5,
      evidence: [
        card('water-boils', 'يغلي الماء عند 100 درجة مئوية عند مستوى سطح البحر.',
          'USGS: Facts About Water', 'https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water'),
        card('water-freezes', 'يتجمّد الماء النقي عند صفر درجة مئوية.',
          'Britannica: Seawater, thermal properties', 'https://www.britannica.com/science/seawater/Thermal-properties'),
      ],
      claims: [
        claim('freezes-100', 'يتجمّد الماء النقي عند 100 درجة مئوية.', 'incorrect', 'water-freezes',
          'بطاقة التجمّد تقول إن الماء النقي يتجمّد عند صفر درجة، لا عند 100.'),
        claim('cold-water-exam', 'شرب الماء البارد يجعلك تنجح في الامتحان.', 'unsupported', null,
          'البطاقات تتحدث عن غليان الماء وتجمّده، ولا تذكر الامتحانات. لا يوجد دليل هنا.'),
        claim('boils-100', 'يغلي الماء عند 100 درجة مئوية عند مستوى سطح البحر.', 'supported', 'water-boils',
          'بطاقة الغليان تقول الشيء نفسه.'),
      ],
    },
    {
      id: 'secret-case',
      activityId: 'ai-detective.secret-case',
      objectiveId: 'AD-02',
      title: 'القضية السرية',
      blurb: 'التحدي الأخير للمحقق',
      requires: ['underwater', 'space', 'animal-museum', 'science-lab'],
      rubricVersion: 'ad-secret-1',
      masteryThreshold: 5,
      evidence: [
        card('spider-legs', 'العنكبوت ليس حشرة. للعنكبوت ثمانية أرجل، أما الحشرة فلها ستة.',
          'Royal Ontario Museum: Spiders in our backyard', 'https://www.rom.on.ca/magazine/spiders-our-backyard'),
        card('bees-honey', 'يجمع النحل رحيق الأزهار، ثم يحوّله إلى عسل داخل الخلية.',
          'Britannica: How is honey made?', 'https://www.britannica.com/science/How-Is-Honey-Made'),
        card('earth-spins', 'تدور الأرض حول نفسها دورة كاملة كل 24 ساعة تقريبًا، فيكون نصفها في النهار ونصفها في الليل.',
          "ESO Supernova: Earth's rotation", 'https://supernova.eso.org/exhibition/0203/?lang=en'),
      ],
      claims: [
        claim('bees-love-kids', 'النحل يصنع العسل من رحيق الأزهار لأنه يحب الأطفال.', 'unsupported', null,
          'انتبه! الجزء الأول صحيح: بطاقة النحل تقول إن العسل يُصنع من الرحيق. لكن السبب «لأنه يحب الأطفال» لا يوجد عليه أي دليل. عندما يكون جزء من الادعاء بلا دليل، لا نستطيع أن نقول إنه مدعوم كله.'),
        claim('spider-insect', 'العنكبوت حشرة لها ستة أرجل.', 'incorrect', 'spider-legs',
          'بطاقة العنكبوت تقول إنه ليس حشرة وله ثمانية أرجل.'),
        claim('earth-day-night', 'تدور الأرض حول نفسها مرة كل 24 ساعة تقريبًا، فيحدث الليل والنهار.', 'supported', 'earth-spins',
          'بطاقة دوران الأرض تقول الشيء نفسه.'),
      ],
    },
  ],
};
