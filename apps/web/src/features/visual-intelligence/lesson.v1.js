// T06 / Lesson 01 "How AI Sees": content, version 1.
// Follows docs/VISUAL_INTELLIGENCE_GRADE4_GUIDE.md §5. Arabic text is a first draft for teacher review.
// Content is kept apart from the UI so it can be versioned and later loaded by the T03 lesson engine.

const mix = (id, name, target, hints, success) => ({
  id, type: 'mix', objectiveId: 'VI-02', name, target, tolerance: 5, hints, success,
});

export const lesson = {
  activityId: 'visual-intelligence.g4.l01-how-ai-sees',
  version: '1.0.0',
  title: 'كيف يرى الذكاء الاصطناعي الصور؟',
  objectives: [
    { id: 'VI-01', text: 'يوضّح أن الصورة الرقمية مكوّنة من بكسلات.' },
    { id: 'VI-02', text: 'يغيّر قيم الأحمر والأخضر والأزرق (RGB) ويفسّر تغيّر اللون بخلط الضوء.' },
    { id: 'VI-03', text: 'يربط عدد البكسلات بكمية التفاصيل في الصورة.' },
  ],

  // Temporary authored image (drawn in code, not AI-generated): see sample-image.js.
  image: { id: 'placeholder-rocket', alt: 'صاروخ أبيض وأحمر ينطلق في سماء ليلية' },

  screens: [
    {
      id: 'through-eyes',
      title: 'بعيون الذكاء الاصطناعي',
      dialogue: [
        'أنت ترى صاروخًا. لكن ماذا يرى الحاسوب؟',
        'الحاسوب لا يرى أشكالًا. هو يقرأ <b>أرقامًا</b>. هذه أرقام حقيقية من المربع الصغير المحدَّد على الصورة.',
      ],
    },
    {
      id: 'pixel-discovery',
      title: 'اكتشف البكسل',
      dialogue: [
        'كبّر الصورة وستجد أنها مربعات صغيرة اسمها <b>بكسلات</b>.',
        'اضغط على أي بكسل (أو استخدم الأسهم) لترى مكانه وأرقامه الثلاثة.',
      ],
    },
    {
      id: 'colour-lab',
      title: 'مختبر الألوان',
      dialogue: [
        'كل بكسل فيه ثلاثة أضواء صغيرة: <span class="r">أحمر</span> و<span class="g">أخضر</span> و<span class="b">أزرق</span>. كل ضوء من 0 (مطفأ) إلى 255 (أقوى ما يمكن).',
        'اختر لونًا هدفًا، ثم حرّك المزلاجات حتى يطابقه لونك.',
      ],
    },
    {
      id: 'resolution',
      title: 'تحدّي الدقّة',
      dialogue: [
        'هذه صورة مصغّرة جدًا. هل تعرف ما هي؟',
        'إن لم تعرف، اضغط «زِد البكسلات» وخمّن مرة أخرى.',
      ],
    },
    {
      id: 'skill-unlocked',
      title: 'افتح المهارة',
      dialogue: ['أجب عن الأسئلة الثلاثة لتفتح مهارة <b>رؤية البكسل</b>. يمكنك المحاولة أكثر من مرة.'],
    },
  ],

  throughEyes: {
    block: { x: 58, y: 47, w: 3, h: 3 }, // around the rocket window, in source pixels
    question: {
      id: 'through-eyes-warmup',
      prompt: 'برأيك، كيف يحفظ الحاسوب هذه الصورة؟ (سؤال للتفكير، ليس عليه درجة)',
      options: [
        { id: 'numbers', text: 'أرقام' },
        { id: 'words', text: 'كلمات' },
        { id: 'drawing', text: 'رسمة صغيرة' },
      ],
      response: 'فكرة جيدة! لنكتشف معًا. الحاسوب يحفظ لكل مربع صغير ثلاثة أرقام.',
    },
  },

  pixelDiscovery: { zoomLevels: [1, 2, 4, 8] },

  colourLab: {
    note: 'نحن نخلط <b>ضوءًا</b> وليس ألوانًا مائية: الأحمر والأخضر معًا يعطيان أصفر على الشاشة!',
    targets: [
      mix('mix-yellow', 'أصفر', { r: 255, g: 255, b: 0 },
        ['الأصفر يأتي من ضوأين معًا. جرّب الأحمر والأخضر.', 'الهدف: أحمر 255، أخضر 255، أزرق 0.'],
        'أحسنت! أحمر + أخضر = أصفر.'),
      mix('mix-cyan', 'سماوي', { r: 0, g: 255, b: 255 },
        ['السماوي يأتي من ضوأين معًا. جرّب الأخضر والأزرق.', 'الهدف: أحمر 0، أخضر 255، أزرق 255.'],
        'رائع! أخضر + أزرق = سماوي.'),
      mix('mix-white', 'أبيض', { r: 255, g: 255, b: 255 },
        ['ماذا يحدث لو شغّلنا كل الأضواء؟', 'الهدف: أحمر 255، أخضر 255، أزرق 255.'],
        'ممتاز! كل الأضواء بأقوى قوة = أبيض.'),
    ],
  },

  resolution: {
    levels: [4, 8, 16, 32, 64],
    item: {
      id: 'resolution-guess',
      type: 'choice',
      objectiveId: 'VI-03',
      prompt: 'ما هذه الصورة؟',
      options: [
        { id: 'rocket', text: 'صاروخ' },
        { id: 'pencil', text: 'قلم رصاص' },
        { id: 'tree', text: 'شجرة' },
        { id: 'fish', text: 'سمكة' },
      ],
      correctOptionId: 'rocket',
      hints: [],
      feedback: {
        correct: 'صحيح، إنه صاروخ! كلما زادت البكسلات ظهرت تفاصيل أكثر.',
        incorrect: 'ليس بعد. جرّب أن تزيد البكسلات لترى تفاصيل أكثر.',
      },
    },
    explain: 'كلما زاد عدد البكسلات، استطاع الحاسوب (ونحن أيضًا) رؤية تفاصيل أكثر.',
  },

  assessment: {
    rubricVersion: 'vi-l01-rubric-1',
    masteryThreshold: 3, // 3/3, retries allowed without penalty
    skillId: 'pixel_vision',
    rewardName: 'نظارة رؤية البكسل',
    items: [
      {
        id: 'q-pixel',
        type: 'choice',
        objectiveId: 'VI-01',
        prompt: 'ما البكسل؟',
        options: [
          { id: 'square', text: 'أصغر مربع لون في الصورة الرقمية' },
          { id: 'camera', text: 'نوع من الكاميرات' },
          { id: 'app', text: 'برنامج للرسم' },
          { id: 'letter', text: 'حرف داخل كلمة' },
        ],
        correctOptionId: 'square',
        hints: ['تذكّر ما رأيته عندما كبّرت صورة الصاروخ.'],
        feedback: {
          correct: 'صحيح! الصورة مكوّنة من بكسلات كثيرة.',
          incorrect: 'ليس تمامًا. ارجع إلى شاشة «اكتشف البكسل» وكبّر الصورة.',
        },
      },
      {
        id: 'q-rgb',
        type: 'choice',
        objectiveId: 'VI-02',
        prompt: 'بكسل قيمه: أحمر 0، أخضر 0، أزرق 0. ما لونه؟',
        options: [
          { id: 'white', text: 'أبيض' },
          { id: 'black', text: 'أسود' },
          { id: 'gray', text: 'رمادي' },
          { id: 'red', text: 'أحمر' },
        ],
        correctOptionId: 'black',
        hints: ['الرقم 0 يعني أن الضوء مطفأ.'],
        feedback: {
          correct: 'صحيح! كل الأضواء مطفأة = أسود.',
          incorrect: 'فكّر: ماذا يحدث إذا أطفأنا كل الأضواء؟',
        },
      },
      {
        id: 'q-detail',
        type: 'choice',
        objectiveId: 'VI-03',
        prompt: 'صورتان للشيء نفسه: الأولى 4 × 4 والثانية 32 × 32. أيهما فيها تفاصيل أكثر؟',
        options: [
          { id: 'big', text: 'صورة 32 × 32، لأن فيها 1024 بكسلًا' },
          { id: 'small', text: 'صورة 4 × 4، لأن بكسلاتها أكبر' },
          { id: 'same', text: 'متساويتان، لأنهما للشيء نفسه' },
          { id: 'dark', text: 'صورة 32 × 32، لأن ألوانها أغمق' },
        ],
        correctOptionId: 'big',
        hints: ['تذكّر تحدّي الدقّة: متى عرفت أنه صاروخ؟'],
        feedback: {
          correct: 'صحيح! بكسلات أكثر = تفاصيل أكثر.',
          incorrect: 'ليس تمامًا. ما الذي جعل الصاروخ أوضح في تحدّي الدقّة؟',
        },
      },
    ],
  },
};

// Practice items are recorded as learning evidence but do not decide mastery.
lesson.practiceItems = [...lesson.colourLab.targets, lesson.resolution.item];
