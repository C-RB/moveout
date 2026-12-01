import { AppText } from '../../components/AppText.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { spaceBetween } from '../../theme/layout.js';
import { colors } from '../../theme/tokens.js';

interface SetProgressProps {
  currentSet: number;
  totalSets: number;
  goal: string;
  /** Avance de la serie actual, entre 0 y 1. */
  value: number;
}

export function SetProgress({ currentSet, totalSets, goal, value }: SetProgressProps) {
  return (
    <>
      <view style={spaceBetween}>
        <AppText variant="caption" color={colors.textMuted}>
          Serie {currentSet} de {totalSets}
        </AppText>
        <AppText variant="caption" color={colors.accent}>{goal}</AppText>
      </view>
      <ProgressBar value={value} />
    </>
  );
}
