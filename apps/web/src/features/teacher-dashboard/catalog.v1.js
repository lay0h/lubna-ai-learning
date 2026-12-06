// COPY of the T17 catalog (PR #26). Merge into one shared catalog when both are merged.
//
// T17 — catalog of what can appear on the progress page, version 1.
// World IDs match curriculum/grade-4 (T03). Activity IDs match what each activity emits in its
// `lubna:activity-result` event (T02, T06, T09, T11, T12 and the final mission). Skill IDs follow the
// T13 skill catalog (curriculum/learning-outcomes/t13-skills-v1.json, PR #22) where one exists.
// Arabic text is a first draft for teacher review.

export const catalog = {
  version: '1.0.0',
  worlds: [
    {
      id: 'discover_ai', title: 'عالم الاكتشاف',
      lessons: [
        { activityId: 'discover-ai.ai-around-me', title: 'الذكاء الاصطناعي حولي', skillIds: ['DA-01'] },
        { activityId: 'discover-ai.human-vs-ai', title: 'الإنسان والذكاء الاصطناعي', skillIds: ['t13-human-responsibility'] },
        { activityId: 'discover-ai.responsible-ai', title: 'أستخدمه بمسؤولية', skillIds: ['t13-responsible-use'] },
      ],
    },
    {
      id: 'visual_intelligence', title: 'عالم الرؤية',
      lessons: [
        { activityId: 'visual-intelligence.g4.l01-how-ai-sees', title: 'كيف يرى الذكاء الاصطناعي الصور؟', skillIds: ['VI-02'] },
      ],
    },
    {
      id: 'language_lab', title: 'عالم سر الكلام',
      lessons: [
        { activityId: 'language-lab.patterns', title: 'سر الأنماط', skillIds: ['t13-word-pattern'] },
        { activityId: 'language-lab.context', title: 'سر السياق', skillIds: ['t13-word-context'] },
      ],
    },
    {
      id: 'ai_detective', title: 'عالم المحقق الذكي',
      lessons: [
        { activityId: 'ai-detective.underwater', title: 'عالم البحار', skillIds: ['t13-claim-status', 't13-relevant-evidence'] },
        { activityId: 'ai-detective.space', title: 'عالم الفضاء', skillIds: ['t13-claim-status', 't13-relevant-evidence'] },
        { activityId: 'ai-detective.animal-museum', title: 'متحف الحيوانات', skillIds: ['t13-claim-status', 't13-relevant-evidence'] },
        { activityId: 'ai-detective.science-lab', title: 'مختبر العلوم', skillIds: ['t13-claim-status', 't13-relevant-evidence'] },
        { activityId: 'ai-detective.secret-case', title: 'القضية السرية', skillIds: ['t13-claim-status', 't13-relevant-evidence'] },
      ],
    },
    {
      id: 'prompt_lab', title: 'عالم الأوامر',
      lessons: [
        { activityId: 'prompt-lab.different-prompts', title: 'نفس المهمة، أوامر مختلفة', skillIds: ['t13-prompt-context'] },
        { activityId: 'prompt-lab.add-context', title: 'أضف السياق', skillIds: ['t13-prompt-context'] },
        { activityId: 'prompt-lab.create-prompt', title: 'اصنع أمرك', skillIds: ['t13-prompt-context'] },
        { activityId: 'prompt-lab.prompt-coach', title: 'مدرب الأوامر', skillIds: ['t13-prompt-improvement'] },
        { activityId: 'prompt-lab.refine-compare', title: 'حسّن وقارن', skillIds: ['t13-prompt-improvement'] },
      ],
    },
  ],
  missionActivityId: 'final-mission.octopus-poster',

  // Achievements are earned ONLY from recorded results. Each has a plain rule the tests check.
  // `accessory` is the avatar accessory it unlocks for Lubna (IDs from the T01/T03 avatar:
  // glasses, crown, antenna, bowtie, star, flower, heart, leaf, headband, moon). Applying it is T03/T04's
  // decision; T17 only reports which ones are earned. Names follow the Grade 4 visual guide's rewards.
  achievements: [
    { id: 'first-step', title: 'الخطوة الأولى', how: 'أكمل أي درس.', accessory: 'star', accessoryName: 'نجمة' },
    { id: 'explorer', title: 'المستكشف', how: 'أكمل درسًا في كل عالم.', accessory: 'antenna', accessoryName: 'هوائي' },
    { id: 'world-discover_ai', title: 'خبير الاكتشاف', how: 'أكمل كل دروس عالم الاكتشاف.', accessory: 'headband', accessoryName: 'طوق' },
    { id: 'world-visual_intelligence', title: 'نظارة رؤية البكسل', how: 'أتقن درس عالم الرؤية.', accessory: 'glasses', accessoryName: 'نظارة' },
    { id: 'world-ai_detective', title: 'شارة المحقق', how: 'أكمل القضية السرية.', accessory: 'bowtie', accessoryName: 'فيونكة' },
    { id: 'world-prompt_lab', title: 'كاتب الأوامر', how: 'أتقن «مدرب الأوامر» و«حسّن وقارن».', accessory: 'flower', accessoryName: 'وردة' },
    { id: 'mission', title: 'بطل المهمة النهائية', how: 'أكمل المهمة النهائية.', accessory: 'crown', accessoryName: 'تاج' },
  ],
};
