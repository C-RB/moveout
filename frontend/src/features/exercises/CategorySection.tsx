import type { CSSProperties } from '@lynx-js/types';
import type { Exercise } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { SectionTitle } from '../../components/SectionTitle.js';
import { column, spaceBetween } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';
import { ExerciseCard } from './ExerciseCard.js';

const sectionStyle: CSSProperties = { ...column, gap: spacing.md };

export function CategorySection({ category, exercises }: { category: string; exercises: Exercise[] }) {
  return (
    <view style={sectionStyle}>
      <view style={spaceBetween}>
        <SectionTitle>{category}</SectionTitle>
        <AppText variant="caption" color={colors.accent}>
          {exercises.length === 1 ? '1 ejercicio' : `${exercises.length} ejercicios`}
        </AppText>
      </view>
      {exercises.map((exercise) => (
        <ExerciseCard key={exercise.id} exercise={exercise} />
      ))}
    </view>
  );
}
