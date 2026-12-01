import { column } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface ScreenIntroProps {
  eyebrow: string;
  title: string;
}

/** Encabezado de las pantallas de pausa, sin botón para volver. */
export function ScreenIntro({ eyebrow, title }: ScreenIntroProps) {
  return (
    <view style={{ ...column, gap: spacing.xs }}>
      <AppText variant="caption" color={colors.accent}>{eyebrow}</AppText>
      <AppText variant="screenName">{title}</AppText>
    </view>
  );
}
