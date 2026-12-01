import { column, fill, row, surface } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import type { IconName } from './icons.js';

interface CalloutProps {
  title: string;
  text: string;
  tone?: 'info' | 'warning';
  icon?: IconName;
}

export function Callout({ title, text, tone = 'info', icon }: CalloutProps) {
  const warning = tone === 'warning';
  return (
    <view
      style={{
        ...surface,
        ...row,
        gap: spacing.md,
        padding: spacing.lg,
        borderColor: warning ? colors.warning : colors.border,
        backgroundColor: warning ? colors.warningBackground : colors.surface,
      }}
    >
      {icon && <Icon name={icon} size={22} />}
      <view style={{ ...column, ...fill, gap: spacing.xs }}>
        <AppText variant="bodyStrong" color={warning ? colors.warning : colors.textPrimary}>{title}</AppText>
        <AppText variant="caption" color={colors.textMuted}>{text}</AppText>
      </view>
    </view>
  );
}
