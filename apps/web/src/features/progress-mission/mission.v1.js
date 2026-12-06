// T17 — Final mission content, version 1: "A science-fair poster about the octopus".
// One task that uses a skill from every world. The assistant's reply is a PRE-WRITTEN teaching example.
// The evidence card keeps to what its reference page says (Britannica Kids, checked 2026-12-06).
// Arabic text is a first draft for teacher review.

const opt = (...pairs) => pairs.map(([id, text, extra]) => ({ id, text, ...(extra ?? {}) }));

export const mission = {
  activityId: 'final-mission.octopus-poster',
  version: '1.0.0',
  rubricVersion: 'mission-1',
  title: 'المهمة النهائية: ملصق الأخطبوط',
  intro: 'معرض العلوم بعد أسبوع! ستصنع ملصقًا عن الأخطبوط بمساعدة المساعد الذكي. ستحتاج كل ما تعلّمته.',
  exampleLabel: 'رد تجريبي كتبه فريق لُبنى مسبقًا، وليس من ذكاء اصطناعي حقيقي.',
  masteryThreshold: 7,
  steps: [
    {
      id: 'ask',
      world: 'prompt_lab',
      title: 'اطلب بوضوح',
      lead: 'تريد 3 معلومات قصيرة عن الأخطبوط، يفهمها زملاؤك في الصف الرابع. أي أمر ترسله؟',
      items: [{
        id: 'ask:prompt', skillId: 't13-prompt-improvement', prompt: 'اختر الأمر الأفضل:',
        options: opt(
          ['vague', '«أخبرني عن الأخطبوط.»'],
          ['clear', '«اكتب 3 معلومات قصيرة عن الأخطبوط لطلاب الصف الرابع.»'],
          ['wrong-audience', '«اكتب بحثًا طويلًا عن الحيوانات البحرية للعلماء.»'],
        ),
        correct: 'clear',
        feedback: { ok: 'أمر واضح: فيه الطلب والموضوع ولمن والطول.', try: 'تذكّر عالم الأوامر: ماذا؟ عن ماذا؟ لمن؟ كم؟' },
      }],
    },
    {
      id: 'check',
      world: 'ai_detective',
      title: 'تحقّق من الرد',
      lead: 'هذا ما ردّ به المساعد. افحص كل جملة بالبطاقة.',
      card: { title: 'الأخطبوط', text: 'للأخطبوط ثماني أذرع وثلاثة قلوب.', source: { name: 'Britannica Kids: Octopus', url: 'https://kids.britannica.com/students/article/octopus/276161' } },
      verdicts: opt(['supported', 'مدعوم', { symbol: '✓' }], ['incorrect', 'خاطئ', { symbol: '✗' }], ['unsupported', 'غير مدعوم', { symbol: '؟' }]),
      items: [
        { id: 'check:hearts', skillId: 't13-claim-status', prompt: 'للأخطبوط ثلاثة قلوب.', correct: 'supported',
          feedback: { ok: 'صحيح، البطاقة تقول ذلك.', try: 'اقرأ البطاقة: كم قلبًا للأخطبوط؟' } },
        { id: 'check:arms', skillId: 't13-claim-status', prompt: 'وله ذراعان فقط.', correct: 'incorrect',
          feedback: { ok: 'صحيح، البطاقة تقول ثماني أذرع.', try: 'اقرأ البطاقة: كم ذراعًا للأخطبوط؟' } },
        { id: 'check:smart', skillId: 't13-claim-status', prompt: 'وهو أذكى من الدلفين.', correct: 'unsupported',
          feedback: { ok: 'صحيح، البطاقة لا تقارن الذكاء.', try: 'هل تتحدث البطاقة عن الذكاء أصلًا؟' } },
      ],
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
