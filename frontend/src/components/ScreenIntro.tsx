import type { CSSProperties } from '@lynx-js/types';
import { column } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

const intro: CSSProperties = { ...column, gap: spacing.xs };

interface ScreenIntroProps {
  eyebrow: string;
  title: string;
}

export function ScreenIntro({ eyebrow, title }: ScreenIntroProps) {
  return (
    <view style={intro}>
      <AppText variant="caption" color={colors.accent}>{eyebrow}</AppText>
      <AppText variant="screenName">{title}</AppText>
    </view>
  );
}
