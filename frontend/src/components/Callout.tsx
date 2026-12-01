import { column, surface } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface CalloutProps {
  title: string;
  text: string;
  tone?: 'info' | 'warning';
}

export function Callout({ title, text, tone = 'info' }: CalloutProps) {
  const warning = tone === 'warning';
  return (
    <view
      style={{
        ...surface,
        ...column,
        gap: spacing.xs,
        padding: spacing.lg,
        borderColor: warning ? colors.warning : colors.border,
        backgroundColor: warning ? colors.warningBackground : colors.surface,
      }}
    >
      <AppText variant="bodyStrong" color={warning ? colors.warning : colors.accent}>{title}</AppText>
      <AppText variant="caption" color={colors.textMuted}>{text}</AppText>
    </view>
  );
}
