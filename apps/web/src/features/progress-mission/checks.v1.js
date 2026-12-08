// T17 — Pre/post checks, version 1.
// Each world has two PARALLEL forms of 3 questions: the same skills at the same level, with different
// questions, so "after" is not just remembering "before". The pre form is offered only before the
// student has a recorded result in that world. Results are recorded in the shared activity-result shape
// with activityId `check.<worldId>.pre` / `check.<worldId>.post`.
// Arabic text is a first draft for teacher review.

const q = (id, prompt, options, correct) => ({ id, prompt, options: options.map(([oid, text]) => ({ id: oid, text })), correct });

export const checks = {
  version: '1.0.0',
  rubricVersion: 'check-1',
  worlds: {
    discover_ai: {
      pre: [
        q('d-pre-1', 'أيّ هذه يستخدم الذكاء الاصطناعي؟', [['lamp', 'مصباح يضيء بمفتاح'], ['music', 'تطبيق يقترح أغاني قد تعجبك'], ['ruler', 'مسطرة']], 'music'),
        q('d-pre-2', 'الذكاء الاصطناعي…', [['never', 'لا يخطئ أبدًا'], ['can', 'قد يخطئ'], ['feels', 'يشعر مثلنا']], 'can'),
        q('d-pre-3', 'أعطاك تطبيق ذكي إجابة لواجبك. ماذا تفعل؟', [['copy', 'أنسخها'], ['check', 'أتحقّق منها'], ['share', 'أنشرها لأصدقائي']], 'check'),
      ],
      post: [
        q('d-post-1', 'أيّ هذه يستخدم الذكاء الاصطناعي؟', [['calc', 'آلة حاسبة'], ['alarm', 'ساعة منبّه'], ['faces', 'كاميرا جوال تتعرّف على الوجوه']], 'faces'),
        q('d-post-2', 'من يتحمّل مسؤولية القرار المهم؟', [['ai', 'الذكاء الاصطناعي'], ['human', 'الإنسان'], ['nobody', 'لا أحد']], 'human'),
        q('d-post-3', 'طلب تطبيق عنوان بيتك. ماذا تفعل؟', [['write', 'أكتبه'], ['ask', 'أسأل والديّ أولًا'], ['half', 'أكتب نصفه']], 'ask'),
      ],
    },
    visual_intelligence: {
      pre: [
        q('v-pre-1', 'ما البكسل؟', [['square', 'مربع لون صغير في الصورة'], ['camera', 'نوع من الكاميرات'], ['app', 'برنامج رسم']], 'square'),
        q('v-pre-2', 'أحمر 255، أخضر 255، أزرق 255. ما اللون؟', [['black', 'أسود'], ['white', 'أبيض'], ['red', 'أحمر']], 'white'),
        q('v-pre-3', 'أيّ صورة فيها تفاصيل أكثر؟', [['8', '8 × 8 بكسل'], ['64', '64 × 64 بكسل'], ['same', 'متساويتان']], '64'),
      ],
      post: [
        q('v-post-1', 'كيف يحفظ الحاسوب الصورة؟', [['words', 'كلمات'], ['numbers', 'أرقام لكل بكسل'], ['one', 'رسمة واحدة']], 'numbers'),
        q('v-post-2', 'أحمر 0، أخضر 0، أزرق 0. ما اللون؟', [['white', 'أبيض'], ['black', 'أسود'], ['blue', 'أزرق']], 'black'),
        q('v-post-3', 'صورة 4 × 4. كم بكسلًا فيها؟', [['8', '8'], ['16', '16'], ['4', '4']], '16'),
      ],
    },
    language_lab: {
      pre: [
        q('l-pre-1', 'أيّ كلمة من عائلة «كَتَبَ»؟', [['maktaba', 'مَكتبة'], ['madrasa', 'مَدرسة'], ['malab', 'مَلعب']], 'maktaba'),
        q('l-pre-2', 'ما معنى «ساعة» في: «انتظرتك ساعة كاملة»؟', [['watch', 'أداة نلبسها في اليد'], ['hour', 'مدة من الزمن']], 'hour'),
        q('l-pre-3', 'كيف نعرف معنى كلمة لها أكثر من معنى؟', [['length', 'من طولها'], ['context', 'من الكلمات حولها'], ['first', 'من أول حرف فيها']], 'context'),
      ],
      post: [
        q('l-post-1', 'أيّ كلمة من عائلة «لَعِبَ»؟', [['laib', 'لاعِب'], ['katib', 'كاتِب'], ['masbah', 'مَسبح']], 'laib'),
        q('l-post-2', 'ما معنى «العين» في: «شربنا من العين في الجبل»؟', [['eye', 'العضو الذي نرى به'], ['spring', 'نبع ماء']], 'spring'),
        q('l-post-3', 'لماذا يقرأ الذكاء الاصطناعي الجملة كلها، لا الكلمة وحدها؟', [['pretty', 'لأن الجملة أجمل'], ['meaning', 'لأن المعنى يتغيّر حسب السياق'], ['never', 'هو لا يقرأ الجمل']], 'meaning'),
      ],
    },
    ai_detective: {
      pre: [
        q('a-pre-1', 'البطاقة تقول: «الشمس نجم». والمساعد قال: «الشمس كوكب». ما حكمك؟', [['supported', 'مدعوم'], ['incorrect', 'خاطئ'], ['unsupported', 'غير مدعوم']], 'incorrect'),
        q('a-pre-2', 'قال المساعد شيئًا لا تتحدث عنه أي بطاقة. ما حكمك؟', [['supported', 'مدعوم'], ['incorrect', 'خاطئ'], ['unsupported', 'غير مدعوم']], 'unsupported'),
        q('a-pre-3', 'ذكر المساعد مصدرًا لكلامه. ماذا تفعل؟', [['trust', 'أصدّقه فورًا'], ['check', 'أتأكّد أن المصدر يقول ذلك'], ['ignore', 'أتجاهل المصدر']], 'check'),
      ],
      post: [
        q('a-post-1', 'البطاقة تقول: «للأخطبوط ثلاثة قلوب». والمساعد قال: «قلوب الأخطبوط ثلاثة». ما حكمك؟', [['supported', 'مدعوم'], ['incorrect', 'خاطئ'], ['unsupported', 'غير مدعوم']], 'supported'),
        q('a-post-2', 'قال المساعد: «كل الطيور تطير». والبطاقة تقول إن النعامة طائر لا يطير. ما حكمك؟', [['supported', 'مدعوم'], ['incorrect', 'خاطئ'], ['unsupported', 'غير مدعوم']], 'incorrect'),
        q('a-post-3', '«غير مدعوم» تعني…', [['false', 'خاطئ بالتأكيد'], ['no-evidence', 'لا دليل أمامنا يثبته أو ينفيه'], ['true', 'صحيح']], 'no-evidence'),
      ],
    },
    prompt_lab: {
      pre: [
        q('p-pre-1', 'أيّ أمر أوضح؟', [['vague', '«اكتب عن الفضاء.»'], ['clear', '«اكتب 3 جمل عن القمر لطلاب الصف الرابع.»']], 'clear'),
        q('p-pre-2', 'الأمر: «اكتب قصة عن قطة.» ماذا ينقصه؟', [['topic', 'الموضوع'], ['who-length', 'لمن، وكم طولها'], ['verb', 'الطلب']], 'who-length'),
        q('p-pre-3', 'لماذا نحدّد الطول في الأمر؟', [['fit', 'ليكون الرد مناسبًا لما نريد'], ['longer', 'ليصير الأمر أطول'], ['none', 'لا فائدة منه']], 'fit'),
      ],
      post: [
        q('p-post-1', 'أيّ أمر أوضح لأخيك الصغير؟', [['vague', '«اشرح البراكين.»'], ['clear', '«اشرح البراكين لطفل عمره 6 سنوات في جملتين.»']], 'clear'),
        q('p-post-2', 'الأمر: «اقترح 5 ألعاب لطلاب الصف الرابع.» ماذا ينقصه؟', [['who', 'لمن'], ['count', 'العدد'], ['nothing', 'لا ينقصه شيء مهم']], 'nothing'),
        q('p-post-3', 'ردّ المساعد طويل جدًا. ماذا تضيف إلى أمرك؟', [['who', 'لمن'], ['length', 'الطول'], ['topic', 'الموضوع']], 'length'),
      ],
    },
  },
};
