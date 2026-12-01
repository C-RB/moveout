import type { CSSProperties } from '@lynx-js/types';
import type { Exercise } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { IconButton } from '../../components/IconButton.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { column, fill, spaceBetween } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';
import { difficultyLabel, workLabel } from './labels.js';

const content: CSSProperties = { ...spaceBetween, gap: spacing.md };

const texts: CSSProperties = { ...column, ...fill, gap: spacing.xs };

export function ExerciseCard({ exercise }: { exercise: Exercise }) {
  const { push } = useNavigation();
  const openDetail = () => push({ name: 'exerciseDetail', exerciseId: exercise.id });
  const openConfig = () => push({ name: 'exerciseConfig', exerciseId: exercise.id });

  return (
    <Card>
      <view style={content}>
        <view bindtap={openDetail} style={texts}>
          <AppText variant="heading">{exercise.name}</AppText>
          <AppText variant="caption">
            {difficultyLabel[exercise.difficulty]} · {exercise.spaceRequired}
          </AppText>
          <AppText variant="label">
            {exercise.sets} series · {workLabel(exercise)}
          </AppText>
        </view>
        <IconButton icon="editDark" background={colors.textPrimary} onTap={openConfig} />
      </view>
    </Card>
  );
}
