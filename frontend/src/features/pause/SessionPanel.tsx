import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { column, fill, row, surface } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';
import type { RoutineProgress } from './useRoutineProgress.js';

interface SessionPanelProps {
  progress: RoutineProgress;
  totalSets: number;
  secondsPerRep: number;
}

function formatClock(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

function Metric({ label, value, highlight }: { label: string; value: string; highlight: boolean }) {
  return (
    <view style={{ ...surface, ...column, ...fill, gap: spacing.xs, padding: spacing.md }}>
      <AppText variant="label" color={highlight ? colors.accent : colors.textSubtle}>{label}</AppText>
      <AppText variant="title" color={highlight ? colors.textPrimary : colors.accent}>{value}</AppText>
    </view>
  );
}

/** Serie, repeticiones y tiempo estimado que falta para terminar la serie. */
export function SessionPanel({ progress, totalSets, secondsPerRep }: SessionPanelProps) {
  const remainingSeconds = (progress.repsPerSet - progress.reps) * secondsPerRep;
  return (
    <Card>
      <AppText variant="caption">Serie {progress.currentSet} de {totalSets}</AppText>
      <ProgressBar value={progress.currentSet / totalSets} />
      <view style={{ ...row, gap: spacing.sm }}>
        <Metric label="Repeticiones" value={`${progress.reps}/${progress.repsPerSet}`} highlight={false} />
        <Metric label="Tiempo restante" value={formatClock(remainingSeconds)} highlight />
      </view>
    </Card>
  );
}
