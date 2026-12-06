// T12 — Prompt Lab: content, version 1.
// Lesson IDs match the prompt_lab world in curriculum/grade-4 (T03).
// "Assistant answers" in lesson 1 are PRE-AUTHORED teaching examples written by the team, not real AI output.
// Texts are kept short for 9–10-year-olds. Arabic text is a first draft for teacher review.

const opt = (...pairs) => pairs.map(([id, text]) => ({ id, text }));

// The rubric used whenever a child writes a prompt (lessons 4 and 5).
const turtleRubric = {
  version: 'pl-rubric-1',
  task: 'تريد قصة عن سلحفاة، تقرؤها لزملائك في الصف الرابع.',
  criteria: [
    { id: 'action', label: 'الطلب', tip: 'ابدأ بفعل يقول ما تريد، مثل: «اكتب».',
      // Imperatives plus polite request words children use («أريد»، «ممكن»). «صِف» is left out:
      // after normalisation it matches «صفي» / «الصف».
      verbs: ['اكتب', 'اشرح', 'اقترح', 'اعط', 'ساعد', 'لخص', 'اذكر', 'انشئ', 'احك', 'الف', 'اريد', 'ابغي', 'ممكن', 'احتاج', 'تستطيع', 'يمكنك'] },
    { id: 'topic', label: 'الموضوع', tip: 'اذكر الموضوع: «عن سلحفاة».', keywords: ['سلحف', 'سلاحف'] },
    { id: 'audience', label: 'لمن', tip: 'قل لمن: «لزملائي في الصف الرابع».',
      keywords: ['طلاب', 'طالب', 'اطفال', 'طفل', 'الصف', 'لصف', 'صفي', 'سنوات', 'عمري', 'زملا', 'اصدقا', 'اخي', 'اختي'] }, // «لصف» covers «للصف»
    { id: 'length', label: 'الطول', tip: 'حدّد الطول: «في 5 جمل».' },
  ],
};

export const content = {
  version: '1.0.0',
  title: 'عالم الأوامر',
  intro: 'المساعد الذكي يفعل ما تطلبه بالضبط. كلما كان <b>أمرك أوضح</b>، كانت النتيجة أقرب لما تريد.',
  exampleLabel: 'مثال تعليمي كتبه فريق لُبنى، وليس من ذكاء اصطناعي حقيقي.',
  rubric: turtleRubric,

  lessons: [
    {
      id: 'different-prompts',
      type: 'compare',
      activityId: 'prompt-lab.different-prompts',
      objectiveId: 'PL-01',
      skill: 'prompt_specificity',
      title: 'نفس المهمة، أوامر مختلفة',
      blurb: 'أي أمر أوضح؟',
      rubricVersion: 'pl-compare-1',
      masteryThreshold: 5,
      items: [
        {
          id: 'gift',
          goal: 'سارة تريد 3 أفكار لهدية تصنعها بيدها لأمها.',
          a: { prompt: 'أعطني أفكارًا.', answer: 'سيارة، رحلة، حاسوب، كتاب، ساعة، دراجة، هاتف…' },
          b: { prompt: 'أعطني 3 أفكار لهدية بسيطة أصنعها بيدي لأمي.', answer: '1. بطاقة مرسومة. 2. إطار صور ملوّن. 3. علبة مزيّنة.' },
          better: 'b',
          why: opt(['longer', 'لأنه أطول'], ['details', 'لأنه يذكر العدد، ولمن الهدية، وكيف تُصنع'], ['word', 'لأن فيه كلمة «أعطني»']),
          whyCorrect: 'details',
        },
        {
          id: 'volcano',
          goal: 'خالد يريد شرحًا عن البراكين يفهمه أخوه الصغير.',
          a: { prompt: 'اشرح البراكين لطفل عمره 7 سنوات، في جملتين.', answer: 'البركان جبل يخرج منه صخر ذائب حار جدًا. يخرج عندما يشتدّ الضغط تحت الأرض.' },
          b: { prompt: 'ما البراكين؟', answer: 'البركان فتحة في القشرة الأرضية تندفع منها الصُّهارة والغازات نتيجة ارتفاع الضغط في الوشاح…' },
          better: 'a',
          why: opt(['question', 'لأنه سؤال'], ['starts', 'لأنه يبدأ بكلمة «اشرح»'], ['who-length', 'لأنه يذكر لمن الشرح، وكم يكون طوله']),
          whyCorrect: 'who-length',
        },
        {
          id: 'team-name',
          goal: 'نورة تريد اسمًا لفريقها في مسابقة العلوم.',
          a: { prompt: 'اقترح أسماء.', answer: 'محمد، ليلى، النجوم، الأسود، البرق، سارة…' },
          b: { prompt: 'اقترح 5 أسماء مرحة لفريق علوم من طالبات الصف الرابع.', answer: 'مكتشفات الكواكب، عالِمات الغد، فريق الذرّة، نجمات المختبر، صائدات الأفكار.' },
          better: 'b',
          why: opt(['topic-who', 'لأنه يذكر الموضوع، ولمن الأسماء، وعددها'], ['fun', 'لأن فيه كلمة «مرحة» فقط'], ['short', 'لأن الأوامر القصيرة أفضل دائمًا']),
          whyCorrect: 'topic-who',
        },
      ],
    },
    {
      id: 'add-context',
      type: 'missing',
      activityId: 'prompt-lab.add-context',
      objectiveId: 'PL-01',
      skill: 'prompt_specificity',
      title: 'أضف السياق',
      blurb: 'ما الذي ينقص الأمر؟',
      rubricVersion: 'pl-missing-1',
      masteryThreshold: 3,
      options: opt(['who', 'لمن؟'], ['how-many', 'كم؟'], ['topic', 'عن ماذا؟'], ['format', 'بأي شكل؟']),
      items: [
        { id: 'rabbit', goal: 'تريد قصة لأختك، عمرها 6 سنوات.', prompt: 'اكتب قصة عن أرنب.', missing: 'who',
          feedback: 'صحيح! أضف: «لطفلة عمرها 6 سنوات».' },
        { id: 'water', goal: 'تريد قائمة قصيرة تحفظها.', prompt: 'اذكر فوائد شرب الماء.', missing: 'how-many',
          feedback: 'صحيح! أضف: «اذكر 3 فوائد».' },
        { id: 'bees', goal: 'تريد أن تتعلّم عن النحل.', prompt: 'اكتب لي 4 جمل لطالب في الصف الرابع.', missing: 'topic',
          feedback: 'صحيح! الأمر لا يقول عن ماذا. أضف: «عن النحل».' },
        { id: 'seed', goal: 'تريد خطوات تلصقها على الثلاجة.', prompt: 'اشرح لي كيف أزرع بذرة، لطفل في التاسعة.', missing: 'format',
          feedback: 'صحيح! أضف: «في خطوات مرقّمة».' },
      ],
    },
    {
      id: 'create-prompt',
      type: 'build',
      activityId: 'prompt-lab.create-prompt',
      objectiveId: 'PL-01',
      skill: 'prompt_specificity',
      title: 'اصنع أمرك',
      blurb: 'ركّب أمرًا من قطع',
      rubricVersion: 'pl-build-1',
      masteryThreshold: 3,
      goal: 'تريد أفكارًا لألعاب في حفل نهاية العام لصفّك.',
      lead: 'اقترح',
      parts: [
        { id: 'count', label: 'كم؟', options: opt(['n5', '5'], ['none', 'بعض'], ['n100', '100']), correct: ['n5'],
          tip: 'عدد محدّد ومعقول يعطيك قائمة تستطيع قراءتها.' },
        { id: 'topic', label: 'ماذا؟', options: opt(['games', 'ألعاب جماعية'], ['food', 'وصفات طبخ'], ['things', 'أشياء']), correct: ['games'],
          tip: 'الهدف ألعاب للحفل.' },
        { id: 'who', label: 'لمن؟', options: opt(['grade4', 'لطلاب الصف الرابع'], ['adults', 'للكبار'], ['nobody', '(بدون)']), correct: ['grade4'],
          tip: 'الحفل لصفّك.' },
        { id: 'format', label: 'بأي شكل؟', options: opt(['list', 'في قائمة مرقّمة'], ['essay', 'في مقال طويل'], ['poem', 'في قصيدة']), correct: ['list'],
          tip: 'القائمة أسهل للاختيار منها.' },
      ],
    },
    {
      id: 'prompt-coach',
      type: 'write',
      activityId: 'prompt-lab.prompt-coach',
      objectiveId: 'PL-01',
      skill: 'prompt_specificity',
      title: 'مدرب الأوامر',
      blurb: 'اكتب أمرك، والمدرب يساعدك',
      rubricVersion: turtleRubric.version,
      masteryThreshold: 1, // the single item is mastered when all four criteria are met (revisions allowed)
      items: [{ id: 'turtle-write' }],
    },
    {
      id: 'refine-compare',
      type: 'revise',
      activityId: 'prompt-lab.refine-compare',
      objectiveId: 'PL-02',
      skill: 'prompt_revision',
      title: 'حسّن وقارن',
      blurb: 'حسّن أمر صديقك، واشرح ماذا تغيّر',
      rubricVersion: turtleRubric.version,
      masteryThreshold: 2,
      before: 'اكتب قصة.',
      friend: 'ريم',
      items: [{ id: 'turtle-revise' }],
    },
  ],

  safetyMessages: {
    empty: 'اكتب أمرك أولًا.',
    'too-long': 'أمرك طويل جدًا. اختصره قليلًا.',
    'personal-info': 'لا تكتب معلوماتك الشخصية، مثل رقم الهاتف أو العنوان. لم نحفظ ما كتبت.',
    unkind: 'لنكتب بلطف. غيّر الكلمة غير اللطيفة. لم نحفظ ما كتبت.',
  },
};
