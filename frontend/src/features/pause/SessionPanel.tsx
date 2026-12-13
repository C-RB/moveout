import type { CSSProperties } from '@lynx-js/types';
import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { column, fill, row, surface } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';
import { formatClock } from './formatClock.js';
import type { RoutineProgress } from './useRoutineProgress.js';

const metric: CSSProperties = { ...surface, ...column, ...fill, gap: spacing.xs, padding: spacing.md };

const metrics: CSSProperties = { ...row, gap: spacing.sm };

interface SessionPanelProps {
  progress: RoutineProgress;
  totalSets: number;
  secondsPerRep: number;
}

function Metric({ label, value, highlight }: { label: string; value: string; highlight: boolean }) {
  return (
    <view style={metric}>
      <AppText variant="label" color={highlight ? colors.accent : colors.textSubtle}>{label}</AppText>
      <AppText variant="title" color={highlight ? colors.textPrimary : colors.accent}>{value}</AppText>
    </view>
  );
}

export function SessionPanel({ progress, totalSets, secondsPerRep }: SessionPanelProps) {
  const remainingSeconds = (progress.repsPerSet - progress.reps) * secondsPerRep;
  return (
    <Card>
      <AppText variant="caption">Serie {progress.currentSet} de {totalSets}</AppText>
      <ProgressBar value={progress.currentSet / totalSets} />
      <view style={metrics}>
        <Metric label="Repeticiones" value={`${progress.reps}/${progress.repsPerSet}`} highlight={false} />
        <Metric label="Tiempo restante" value={formatClock(remainingSeconds)} highlight />
      </view>
    </Card>
  );
}
