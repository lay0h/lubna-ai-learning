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
// Evidence cards are written in simple Arabic like a science-book page. Each one keeps to what its
// public reference page says (checked 2026-12-06). References are in English, for teachers.
// Arabic text is a first draft for teacher review.

const card = (id, title, text, sourceName, url) => ({ id, title, text, source: { name: sourceName, url, language: 'en' } });
const claim = (id, text, verdict, evidenceId, rationale) => ({ id, text, verdict, evidenceId, rationale });

export const content = {
  version: '1.1.0',
  title: 'عالم المحقق الذكي',
  intro: [
    'أهلًا أيها المحقق! أنا لبنى.',
    'المساعدات الذكية تكتب إجابات طويلة وواثقة، لكنها <b>تخلط أحيانًا الصحيح بالخطأ</b>، وقد تذكر مصادر لا تقول ما تدّعيه.',
    'مهمتك: افحص كل جملة في إجابة المساعد، وقارنها ببطاقات الأدلة، ثم احكم عليها.',
  ],
  aiLabel: 'مثال تعليمي كتبه فريق لُبنى مسبقًا، وليس كلامًا من ذكاء اصطناعي حقيقي.',
  verdicts: [
    { id: 'supported', text: 'مدعوم', explain: 'توجد بطاقة تثبته، حتى لو قالته بكلمات مختلفة.' },
    { id: 'incorrect', text: 'خاطئ', explain: 'توجد بطاقة تقول عكسه.' },
    { id: 'unsupported', text: 'غير مدعوم', explain: 'لا توجد بطاقة تثبته أو تنفيه. قد يكون صحيحًا وقد لا يكون، فلا نصدّقه حتى نجد دليلًا.' },
  ],
  noEvidence: { id: 'none', text: 'لا توجد بطاقة تحسمه' },

  cases: [
    {
      id: 'underwater',
      activityId: 'ai-detective.underwater',
      objectiveId: 'AD-01',
      title: 'عالم البحار',
      blurb: 'هل الحوت سمكة؟',
      asker: 'سارة',
      question: 'هل الحوت سمكة؟ وكيف يتنفس الأخطبوط؟',
      rubricVersion: 'ad-case-2',
      masteryThreshold: 7,
      evidence: [
        card('whales', 'الحيتان',
          'الحيتان من الثدييات التي تعيش في البحر. تتنفس الهواء برئتيها، وترضع صغارها الحليب.',
          'NOAA: Marine mammals', 'https://www.noaa.gov/resource-collections/marine-mammals'),
        card('dolphins', 'الدلافين',
          'الدلافين ليست أسماكًا. الأسماك تتنفس بالخياشيم، أما الدلافين فتتنفس الهواء، ولذلك تصعد إلى سطح الماء كثيرًا.',
          'NOAA Ocean Service: Are dolphins fish?', 'https://oceanservice.noaa.gov/facts/dolphin.html'),
        card('octopus', 'الأخطبوط',
          'للأخطبوط ثماني أذرع وثلاثة قلوب. قلبان منها يدفعان الدم إلى الخياشيم، حيث يأخذ الأكسجين من الماء ليتنفس.',
          'Britannica Kids: Octopus', 'https://kids.britannica.com/students/article/octopus/276161'),
      ],
      claims: [
        claim('whale-not-fish', 'الحوت ليس سمكة، بل هو من الثدييات.', 'supported', 'whales',
          'بطاقة «الحيتان» تقول إنها من الثدييات. الكلمات مختلفة قليلًا، لكن المعنى نفسه.'),
        claim('whale-never-surfaces', 'ويستطيع الحوت أن يبقى تحت الماء طوال حياته دون أن يصعد ليتنفس، مثل الأسماك.', 'incorrect', 'whales',
          'بطاقة «الحيتان» تقول إنه يتنفس الهواء برئتيه، فلا بد أن يصعد إلى السطح ليأخذ الهواء. الجملة لا تطابق البطاقة حرفيًا، لكننا استنتجنا أنها خاطئة.'),
        claim('octopus-gills', 'أما الأخطبوط فيتنفس بالخياشيم، وله ثلاثة قلوب.', 'supported', 'octopus',
          'بطاقة «الأخطبوط» تذكر القلوب الثلاثة، وتقول إنه يتنفس بالخياشيم.'),
        claim('octopus-caves', 'والأخطبوط يحب أن يعيش وحيدًا في الكهوف.', 'unsupported', null,
          'قد تكون هذه المعلومة صحيحة أو خاطئة، لكن لا توجد بطاقة تتحدث عن مكان عيش الأخطبوط. المحقق لا يصدّق ولا يكذّب دون دليل.'),
      ],
    },
    {
      id: 'space',
      activityId: 'ai-detective.space',
      objectiveId: 'AD-01',
      title: 'عالم الفضاء',
      blurb: 'لماذا يضيء القمر؟',
      asker: 'خالد',
      question: 'لماذا يضيء القمر في الليل؟ وأين تذهب الشمس؟',
      rubricVersion: 'ad-case-2',
      masteryThreshold: 7,
      evidence: [
        card('moon', 'القمر',
          'القمر لا يضيء بضوء من نفسه، بل يعكس الضوء القادم من الشمس.',
          'NASA Space Place: All About the Moon', 'https://spaceplace.nasa.gov/all-about-the-moon/'),
        card('sun', 'الشمس',
          'الشمس هي أقرب نجم إلينا. والنجم كرة ضخمة من الغاز الساخن المتوهّج.',
          'NASA Space Place: All About the Sun', 'https://spaceplace.nasa.gov/all-about-the-sun/'),
        card('earth', 'دوران الأرض',
          'تدور الأرض حول نفسها مرة كل 24 ساعة تقريبًا. وفي كل لحظة يكون نصف الأرض في النهار، ونصفها الآخر في الليل.',
          "ESO Supernova: Earth's rotation", 'https://supernova.eso.org/exhibition/0203/?lang=en'),
      ],
      claims: [
        claim('moon-fire', 'يضيء القمر في الليل لأن في داخله نارًا مشتعلة.', 'incorrect', 'moon',
          'بطاقة «القمر» تقول إن ضوءه ليس منه، بل هو ضوء الشمس ينعكس عليه.'),
        claim('sun-planet', 'والشمس كوكب صغير قريب من الأرض.', 'incorrect', 'sun',
          'بطاقة «الشمس» تقول إنها نجم، وإنها كرة ضخمة، لا كوكب صغير.'),
        claim('sun-other-half', 'وعندما يكون عندنا ليل، تكون الشمس ما زالت تضيء نصف الأرض الآخر.', 'supported', 'earth',
          'بطاقة «دوران الأرض» تقول إن نصف الأرض في النهار ونصفها في الليل في الوقت نفسه. الشمس لا تختفي، بل نحن ندور بعيدًا عنها.'),
        claim('moon-visit', 'وسيعود رواد الفضاء إلى القمر قريبًا ليبنوا بيوتًا هناك.', 'unsupported', null,
          'هذا توقّع عن المستقبل، ولا توجد بطاقة تتحدث عن رحلات الفضاء. قد يحدث وقد لا يحدث، فلا نحكم عليه دون دليل.'),
      ],
    },
    {
      id: 'animal-museum',
      activityId: 'ai-detective.animal-museum',
      objectiveId: 'AD-01',
      title: 'متحف الحيوانات',
      blurb: 'من يطير ومن لا يطير؟',
      asker: 'نورة',
      question: 'هل كل حيوان له جناحان يستطيع الطيران؟',
      rubricVersion: 'ad-case-2',
      masteryThreshold: 7,
      evidence: [
        card('bats', 'الخفافيش',
          'الخفافيش أقرب إلى الثدييات منها إلى الطيور، وليس لها ريش. وهي الثدييات الوحيدة التي تطير فعلًا.',
          'Britannica Kids: Bat', 'https://kids.britannica.com/kids/article/bat/352835'),
        card('ostrich', 'النعامة',
          'النعامة أكبر الطيور التي تعيش اليوم، وهي لا تستطيع الطيران. لكنها أسرع الطيور جريًا على الأرض.',
          "Smithsonian's National Zoo: Ostrich facts", 'https://nationalzoo.si.edu/animals/news/how-fast-ostrich-and-more-fun-facts'),
        card('squirrel', 'السنجاب الطائر',
          'السنجاب الطائر لا يطير حقًّا، بل ينزلق في الهواء. الخفافيش هي الثدييات الوحيدة القادرة على الطيران الحقيقي.',
          'U.S. National Park Service: How bats fly', 'https://www.nps.gov/subjects/bats/how-bats-fly.htm'),
      ],
      claims: [
        claim('all-birds-fly', 'كل الطيور تستطيع الطيران، لأن لها أجنحة.', 'incorrect', 'ostrich',
          'بطاقة «النعامة» تقول إنها طائر لا يطير. يكفي مثال واحد لنعرف أن «كل» خاطئة.'),
        claim('bat-feathers', 'والخفاش طائر صغير مغطّى بالريش.', 'incorrect', 'bats',
          'بطاقة «الخفافيش» تقول إنه أقرب إلى الثدييات منه إلى الطيور، وليس له ريش.'),
        claim('squirrel-glides', 'أما السنجاب الطائر، فهو ينزلق في الهواء ولا يطير مثل الخفاش.', 'supported', 'squirrel',
          'بطاقة «السنجاب الطائر» تقول الشيء نفسه بكلمات أخرى.'),
        claim('ostrich-egg', 'والنعامة تضع أكبر بيضة بين كل الطيور.', 'unsupported', null,
          'هذه المعلومة صحيحة في الحقيقة! لكن لا توجد بطاقة هنا تتحدث عن البيض. «غير مدعوم» لا تعني «خاطئ»، بل تعني أن الدليل غير موجود أمامنا.'),
      ],
    },
    {
      id: 'science-lab',
      activityId: 'ai-detective.science-lab',
      objectiveId: 'AD-01',
      title: 'مختبر العلوم',
      blurb: 'متى يغلي الماء ومتى يتجمّد؟',
      asker: 'فيصل',
      question: 'متى يغلي الماء؟ ومتى يتجمّد؟',
      rubricVersion: 'ad-case-2',
      masteryThreshold: 7,
      evidence: [
        card('boil-sea', 'غليان الماء',
          'يغلي الماء عند 100 درجة مئوية عند مستوى سطح البحر.',
          'USGS: Facts About Water', 'https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water'),
        card('boil-high', 'الماء في الأماكن العالية',
          'كلما صعدنا إلى مكان أعلى، غلى الماء عند درجة أقل. فعلى ارتفاع 1500 متر تقريبًا يغلي الماء عند 95 درجة تقريبًا.',
          'USGS: Facts About Water', 'https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water'),
        card('freeze', 'تجمّد الماء',
          'يتجمّد الماء النقي عند صفر درجة مئوية. وعندما نضيف إليه الملح، يصبح تجمّده عند درجة أقل من الصفر.',
          'Britannica: Seawater, thermal properties', 'https://www.britannica.com/science/seawater/Thermal-properties'),
      ],
      claims: [
        claim('freeze-zero', 'الماء النقي يتحوّل إلى ثلج عندما تصل حرارته إلى صفر درجة مئوية.', 'supported', 'freeze',
          'بطاقة «تجمّد الماء» تقول ذلك. «يتحوّل إلى ثلج» تعني «يتجمّد».'),
        claim('mountain-hotter', 'وعلى قمة جبل عالٍ يحتاج الماء إلى أكثر من 100 درجة حتى يغلي.', 'incorrect', 'boil-high',
          'بطاقة «الماء في الأماكن العالية» تقول العكس: كلما صعدنا غلى الماء عند درجة أقل.'),
        claim('salt-freezes-warmer', 'ولو أضفت ملحًا إلى الماء، يتجمّد عند درجة أعلى من الصفر.', 'incorrect', 'freeze',
          'بطاقة «تجمّد الماء» تقول إن الملح يجعل التجمّد عند درجة أقل من الصفر، لا أعلى.'),
        claim('boiled-veg', 'والماء المغلي يغسل الخضار أفضل من الماء البارد.', 'unsupported', null,
          'لا توجد بطاقة تتحدث عن غسل الخضار. يبدو الكلام مقنعًا، لكن المحقق يحتاج إلى دليل.'),
      ],
    },
    {
      id: 'secret-case',
      activityId: 'ai-detective.secret-case',
      objectiveId: 'AD-02',
      title: 'القضية السرية',
      blurb: 'المساعد يذكر مصادر… فهل تقول ما يدّعيه؟',
      requires: ['underwater', 'space', 'animal-museum', 'science-lab'],
      asker: 'ريم',
      question: 'هل العنكبوت حشرة؟ وكيف يصنع النحل العسل؟',
      caseNote: 'انتبه! في هذه القضية يذكر المساعد أسماء بطاقات. لا تثق بالاسم: افتح البطاقة وتأكد بنفسك أنها تقول ذلك فعلًا.',
      rubricVersion: 'ad-secret-2',
      masteryThreshold: 7,
      evidence: [
        card('spiders', 'العناكب',
          'العنكبوت ليس حشرة. له ثمانية أرجل، وليس له قرون استشعار ولا أجنحة. أما الحشرة فلها ستة أرجل.',
          'Royal Ontario Museum: Spiders in our backyard', 'https://www.rom.on.ca/magazine/spiders-our-backyard'),
        card('honey-bees', 'نحل العسل',
          'يجمع نحل العسل الرحيق من الأزهار، ثم يحوّله إلى عسل في الخلية. ومن بين آلاف أنواع النحل، أنواع قليلة فقط تصنع العسل.',
          'Britannica: How is honey made?', 'https://www.britannica.com/science/How-Is-Honey-Made'),
        card('honey-water', 'من الرحيق إلى العسل',
          'في الرحيق ماء كثير، وفي العسل ماء أقل بكثير. يحرّك النحل أجنحته فوق العسل ليتبخّر الماء الزائد.',
          'Britannica: How is honey made?', 'https://www.britannica.com/science/How-Is-Honey-Made'),
      ],
      claims: [
        claim('spider-six-cited', 'كما تقول بطاقة «العناكب»: العنكبوت حشرة لأن له ستة أرجل.', 'incorrect', 'spiders',
          'المساعد ذكر بطاقة «العناكب»، لكنها تقول العكس تمامًا: العنكبوت ليس حشرة وله ثمانية أرجل. ذِكر المصدر لا يعني أنه يقول ذلك!'),
        claim('all-bees-cited', 'وكل أنواع النحل تصنع العسل، وهذا مذكور في بطاقة «نحل العسل».', 'incorrect', 'honey-bees',
          'بطاقة «نحل العسل» تقول إن أنواعًا قليلة فقط تصنع العسل. المساعد ذكر المصدر الصحيح، لكنه غيّر ما يقوله.'),
        claim('bees-fan', 'يحرّك النحل أجنحته ليتخلّص العسل من الماء الزائد.', 'supported', 'honey-water',
          'بطاقة «من الرحيق إلى العسل» تقول ذلك بكلمات أخرى.'),
        claim('bees-love-kids-cited', 'والنحل يصنع العسل لأنه يحب الأطفال، كما تشرح بطاقة «نحل العسل».', 'unsupported', null,
          'بطاقة «نحل العسل» تشرح كيف يُصنع العسل، لكنها لا تقول أبدًا إن النحل يحب الأطفال. المساعد نسب إلى البطاقة شيئًا ليس فيها، ولا يوجد دليل آخر.'),
      ],
    },
  ],
};
