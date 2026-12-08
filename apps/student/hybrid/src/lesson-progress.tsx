export function LessonProgress({ current, total, label = 'تقدّم الدرس' }: {
  current: number;
  total: number;
  label?: string;
}) {
  if (total <= 0) return null;
  const position = Math.max(0, Math.min(current, total));
  return <div className="lesson-progress">
    <div className="lesson-progress-track" role="progressbar" aria-label={label}
      aria-valuemin={0} aria-valuemax={total} aria-valuenow={position}>
      <span style={{ width: `${position / total * 100}%` }} />
    </div>
  </div>;
}
