// T06 lesson content, version 1. Arabic text is a first draft for team/teacher review.
// Content lives here (not in the UI) so it can be versioned and later loaded by the T03 lesson engine.

export const lesson = {
  activityId: 'visual-intelligence.pixels-rgb',
  version: '1.0.0',
  title: 'كيف يرى الحاسوب الصور؟',
  objectives: [
    {
      id: 'VI-01',
      text: 'يغيّر قيم الأحمر والأخضر والأزرق (RGB) لبكسل، ويلاحظ تغيّر لونه.',
    },
    {
      id: 'VI-02',
      text: 'يشرح أن الصورة الرقمية مكوّنة من بكسلات، ولكل بكسل ثلاثة أرقام.',
    },
  ],

  intro: [
    'الصورة على الشاشة مكوّنة من مربعات صغيرة جدًا اسمها <b>بكسلات</b>.',
    'كل بكسل له لون واحد. والحاسوب لا يرى اللون، بل يحفظه <b>ثلاثة أرقام</b>: كمية <span class="r">الأحمر</span> و<span class="g">الأخضر</span> و<span class="b">الأزرق</span>.',
    'كل رقم من 0 (لا شيء) إلى 255 (أقصى كمية). جرّب بنفسك!',
  ],

  // Authored example picture (not AI-generated): a palm tree in the desert.
  example: {
    palette: {
      b: { r: 135, g: 206, b: 235 }, // sky
      y: { r: 255, g: 204, b: 0 }, // sun
      g: { r: 46, g: 160, b: 67 }, // palm leaves
      t: { r: 139, g: 90, b: 43 }, // trunk
      s: { r: 237, g: 201, b: 135 }, // sand
    },
    pattern: [
      'bbbbbbyy',
      'bggggbyy',
      'ggbtbggb',
      'bbbtbbbb',
      'bbbtbbbb',
      'bbbtbbbb',
      'ssssssss',
      'ssssssss',
    ],
  },

  check: {
    rubricVersion: 'vi-rubric-1',
    masteryThreshold: 3, // out of 4 items
    items: [
      {
        id: 'mix-yellow',
        type: 'mix',
        objectiveId: 'VI-01',
        prompt: 'اصنع اللون <b>الأصفر</b> باستخدام المزلاجات الثلاثة.',
        target: { r: 255, g: 255, b: 0 },
        tolerance: 30,
        hints: [
          'الأصفر يأتي من خلط الأحمر مع الأخضر.',
          'اجعل الأحمر والأخضر كبيرين جدًا، والأزرق صفرًا.',
        ],
        feedback: {
          correct: 'ممتاز! الأحمر + الأخضر = أصفر على الشاشة.',
          incorrect: 'قريب! انظر إلى المربع وقارنه بالأصفر، ثم عدّل الأرقام.',
        },
      },
      {
        id: 'all-zero',
        type: 'choice',
        objectiveId: 'VI-01',
        prompt: 'إذا كانت قيم البكسل: أحمر 0، أخضر 0، أزرق 0، فما لونه؟',
        options: [
          { id: 'white', text: 'أبيض' },
          { id: 'black', text: 'أسود' },
          { id: 'gray', text: 'رمادي' },
          { id: 'red', text: 'أحمر' },
        ],
        correctOptionId: 'black',
        hints: ['الرقم 0 يعني أنه لا يوجد ضوء من هذا اللون أبدًا.'],
        feedback: {
          correct: 'صحيح! لا ضوء أبدًا = أسود.',
          incorrect: 'ليس تمامًا. الصفر يعني أن البكسل مطفأ تمامًا.',
        },
      },
      {
        id: 'count-pixels',
        type: 'choice',
        objectiveId: 'VI-02',
        prompt: 'صورتنا فيها 8 صفوف و8 أعمدة. كم بكسلًا فيها؟',
        options: [
          { id: '16', text: '16' },
          { id: '64', text: '64' },
          { id: '8', text: '8' },
          { id: '100', text: '100' },
        ],
        correctOptionId: '64',
        hints: ['عدد البكسلات = عدد الصفوف × عدد الأعمدة.'],
        feedback: {
          correct: 'أحسنت! 8 × 8 = 64 بكسلًا.',
          incorrect: 'حاول مرة أخرى: اضرب عدد الصفوف في عدد الأعمدة.',
        },
      },
      {
        id: 'how-stored',
        type: 'choice',
        objectiveId: 'VI-02',
        prompt: 'كيف يحفظ الحاسوب الصورة؟',
        options: [
          { id: 'numbers', text: 'ثلاثة أرقام لكل بكسل: أحمر وأخضر وأزرق' },
          { id: 'words', text: 'يكتب اسم كل لون بالكلمات' },
          { id: 'eyes', text: 'يراها بعينين مثلنا' },
          { id: 'one-number', text: 'رقم واحد للصورة كلها' },
        ],
        correctOptionId: 'numbers',
        hints: ['تذكّر المزلاجات الثلاثة التي استخدمتها في الأعلى.'],
        feedback: {
          correct: 'رائع! الصورة بالنسبة للحاسوب جدول كبير من الأرقام.',
          incorrect: 'فكّر مرة أخرى: ماذا كنت تغيّر عندما تغيّر لون البكسل؟',
        },
      },
    ],
  },
};
