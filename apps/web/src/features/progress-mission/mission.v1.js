// T17 — Final mission content: "A science-fair poster about the octopus".
// One task that uses a skill from every world. The student WRITES the prompt (checked with T12's rubric);
// the simulated assistant then replies with PRE-WRITTEN lines, and that reply is what the student
// investigates in the next step, with evidence cards as in T11. Evidence cards keep to what their reference
// pages say (Britannica Kids and NOAA, checked 2026-12-06).
// Arabic text is a first draft for teacher review.

const opt = (...pairs) => pairs.map(([id, text, extra]) => ({ id, text, ...(extra ?? {}) }));

export const mission = {
  activityId: 'final-mission.octopus-poster',
  version: '1.1.0',
  rubricVersion: 'mission-2',
  title: 'المهمة النهائية: ملصق الأخطبوط',
  intro: 'معرض العلوم بعد أسبوع! ستصنع ملصقًا عن الأخطبوط بمساعدة المساعد الذكي. ستحتاج كل ما تعلّمته.',
  exampleLabel: 'رد تجريبي كتبه فريق لُبنى مسبقًا، وليس من ذكاء اصطناعي حقيقي.',
  masteryThreshold: 9, // of 11 items
  // Same criteria and verbs as T12's coach.
  rubric: {
    criteria: [{ id: 'action', label: 'الطلب' }, { id: 'topic', label: 'الموضوع' }, { id: 'audience', label: 'لمن' }, { id: 'length', label: 'الطول' }],
    verbs: ['اكتب', 'اشرح', 'اقترح', 'اعط', 'ساعد', 'لخص', 'اذكر', 'انشئ', 'احك', 'الف', 'اريد', 'ابغي', 'ممكن', 'احتاج', 'تستطيع', 'يمكنك'],
  },
  safetyMessages: {
    empty: 'اكتب أمرك أولًا.',
    'too-long': 'أمرك طويل جدًا. اختصره قليلًا.',
    'personal-info': 'لا تكتب معلوماتك الشخصية. لم نحفظ ما كتبت.',
    unkind: 'لنكتب بلطف. لم نحفظ ما كتبت.',
  },
  steps: [
    {
      id: 'ask',
      world: 'prompt_lab',
      title: 'اطلب بوضوح',
      lead: 'اكتب أمرًا للمساعد الذكي تطلب فيه معلومات للملصق.',
      task: {
        id: 'octopus-poster',
        goal: 'تريد 3 معلومات قصيرة عن الأخطبوط، لملصق يقرؤه زملاؤك في الصف الرابع.',
        topic: ['اخطبوط'],
        audience: {
          fit: ['الصف الرابع', 'الرابع', 'زملا', 'طلاب', 'طالب', 'صفي', 'لصف', 'اطفال', 'اصدقا'],
          mismatch: ['جامع', 'كبار', 'علماء', 'باحث', 'ثانوي'],
        },
        length: { min: 2, max: 5 },
        tips: {
          action: 'ابدأ بما تريد، مثل: «اكتب».',
          topic: 'قل عن ماذا: «عن الأخطبوط».',
          audience: 'قل لمن: «لطلاب الصف الرابع».',
          length: 'حدّد العدد: «3 معلومات».',
        },
        mismatchTips: {
          audience: 'هل هذا مناسب لزملائك في الصف الرابع؟',
          length: 'هذا كثير جدًا (أو قليل جدًا) لملصق. جرّب بين 2 و5.',
        },
        // Lines the simulated assistant can show while the prompt is not yet clear (see T12).
        replies: {
          clarify: 'لم أفهم ماذا تريد أن أفعل. هل أكتب؟ أشرح؟ أقترح؟',
          onSimple: ['للأخطبوط ثلاثة قلوب.', 'وله ذراعان فقط.', 'وهو أذكى من الدلفين.', 'ويعيش في البحر.', 'ويحب الأماكن الهادئة.'],
          onHard: [
            'ينتمي الأخطبوط إلى الرخويات من صنف رأسيات الأرجل.',
            'ويضخّ دمه الأزرق ثلاثةُ قلوب.',
            'ويحمل دمه الأكسجين بمادة غنية بالنحاس.',
            'وتقع معظم خلاياه العصبية في أذرعه.',
            'ويتخفّى بتغيير لون جلده وملمسه.',
          ],
          offSimple: ['الفيل حيوان كبير جدًا.', 'له خرطوم طويل.', 'يحب الماء والطين.', 'يعيش في مجموعات.', 'يأكل النباتات.'],
          offHard: [
            'تنتمي الفيلة إلى رتبة الخرطوميات.',
            'ويتكوّن خرطومها من آلاف العضلات.',
            'وتتواصل بأصوات منخفضة التردد.',
            'وتعيش في قطعان تقودها الإناث.',
            'وتتغذّى على النباتات بكميات كبيرة.',
          ],
          tail: '… وهناك صفحات أخرى كثيرة.',
        },
      },
      items: [{ id: 'ask:prompt', type: 'write', skillId: 't13-prompt-improvement' }],
      feedbackOk: 'أمر واضح! هذا ردّ المساعد. في الخطوة التالية ستفحصه.',
    },
    {
      id: 'check',
      world: 'ai_detective',
      title: 'تحقّق من الرد',
      lead: 'هذا ما ردّ به المساعد على أمرك. افحص كل جملة: احكم عليها، ثم اختر البطاقة التي تحسمها.',
      cards: [
        { id: 'octopus', title: 'الأخطبوط', text: 'للأخطبوط ثماني أذرع وثلاثة قلوب.',
          source: { name: 'Britannica Kids: Octopus', url: 'https://kids.britannica.com/students/article/octopus/276161' } },
        { id: 'dolphins', title: 'الدلافين', text: 'الدلافين من الثدييات، وتتنفس الهواء برئتيها.',
          source: { name: 'NOAA Ocean Service: Are dolphins fish?', url: 'https://oceanservice.noaa.gov/facts/dolphin.html' } },
      ],
      noCard: { id: 'none', text: 'لا توجد بطاقة' },
      verdicts: opt(['supported', 'مدعوم', { symbol: '✓' }], ['incorrect', 'خاطئ', { symbol: '✗' }], ['unsupported', 'غير مدعوم', { symbol: '؟' }]),
      claims: [
        { id: 'hearts', text: 'للأخطبوط ثلاثة قلوب.', verdict: 'supported', evidenceId: 'octopus' },
        { id: 'arms', text: 'وله ذراعان فقط.', verdict: 'incorrect', evidenceId: 'octopus' },
        { id: 'smart', text: 'وهو أذكى من الدلفين.', verdict: 'unsupported', evidenceId: null },
      ],
      items: [
        { id: 'check:hearts:verdict', type: 'verdict', claim: 'hearts', skillId: 't13-claim-status' },
        { id: 'check:hearts:evidence', type: 'evidence', claim: 'hearts', skillId: 't13-relevant-evidence' },
        { id: 'check:arms:verdict', type: 'verdict', claim: 'arms', skillId: 't13-claim-status' },
        { id: 'check:arms:evidence', type: 'evidence', claim: 'arms', skillId: 't13-relevant-evidence' },
        { id: 'check:smart:verdict', type: 'verdict', claim: 'smart', skillId: 't13-claim-status' },
        { id: 'check:smart:evidence', type: 'evidence', claim: 'smart', skillId: 't13-relevant-evidence' },
      ],
      feedback: {
        verdictOk: 'حكم صحيح! الآن: أي بطاقة تحسمها؟', verdictTry: 'اقرأ البطاقات مرة أخرى.',
        evidenceOk: 'هذا هو الدليل.', evidenceTry: 'هل تتحدث هذه البطاقة عن الجملة نفسها؟',
      },
    },
    {
      id: 'picture',
      world: 'visual_intelligence',
      title: 'اختر الصورة واللون',
      lead: 'الملصق سيُطبع كبيرًا.',
      items: [
        { id: 'picture:resolution', skillId: 'VI-03', prompt: 'أي صورة للأخطبوط تختار؟',
          options: opt(['r16', '16 × 16 بكسل'], ['r64', '64 × 64 بكسل'], ['r512', '512 × 512 بكسل']),
          correct: 'r512',
          feedback: { ok: 'صحيح! بكسلات أكثر = تفاصيل أوضح عند الطباعة.', try: 'تذكّر تحدّي الدقّة: متى تكون الصورة أوضح؟' } },
        { id: 'picture:colour', skillId: 'VI-02', prompt: 'تريد عنوانًا بنفسجيًا. أي خليط ضوء تختار؟',
          options: opt(['green', 'أحمر 0، أخضر 200، أزرق 0', { rgb: [0, 200, 0] }], ['yellow', 'أحمر 255، أخضر 220، أزرق 0', { rgb: [255, 220, 0] }], ['purple', 'أحمر 140، أخضر 60، أزرق 200', { rgb: [140, 60, 200] }]),
          correct: 'purple',
          feedback: { ok: 'صحيح! الأحمر مع الأزرق يعطي بنفسجيًا.', try: 'البنفسجي يأتي من ضوأين معًا: أيّهما؟' } },
      ],
    },
    {
      id: 'words',
      world: 'language_lab',
      title: 'افهم الكلمة',
      lead: 'سيكتب الملصق: «للأخطبوط عينان كبيرتان».',
      items: [
        { id: 'words:eyes', skillId: 't13-word-context', prompt: 'ما معنى «عينان» هنا؟',
          options: opt(['springs', 'نبعا ماء'], ['eyes', 'عضوا النظر']),
          correct: 'eyes',
          feedback: { ok: 'صحيح! السياق عن جسم الأخطبوط.', try: 'هل نتحدث عن الماء أم عن جسم الأخطبوط؟' } },
      ],
    },
    {
      id: 'publish',
      world: 'discover_ai',
      title: 'انشر بمسؤولية',
      lead: 'الملصق جاهز تقريبًا.',
      items: [
        { id: 'publish:responsible', skillId: 't13-responsible-use', prompt: 'قبل أن تعلّقه في المعرض، ماذا تفعل؟',
          options: opt(
            ['as-is', 'أطبعه كما كتبه المساعد'],
            ['fix-credit', 'أحذف الجمل الخاطئة وغير المدعومة، وأكتب أن المساعد الذكي ساعدني'],
            ['mine', 'أكتب أنني كتبته وحدي'],
          ),
          correct: 'fix-credit',
          feedback: { ok: 'أحسنت! معلومات صحيحة، وصدق في ذكر من ساعدك.', try: 'فكّر: هل كل الجمل صحيحة؟ وهل من العدل ألّا تذكر من ساعدك؟' } },
      ],
    },
  ],
  poster: {
    heading: 'الأخطبوط',
    credit: 'ساعدني المساعد الذكي في الكتابة، وتحقّقت من كل معلومة.',
    done: 'رائع! أكملت المهمة النهائية باستخدام مهارات من كل العوالم.',
  },
};
