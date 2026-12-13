import type { CSSProperties } from '@lynx-js/types';
import { column, fill, row, surface } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import type { IconName } from './icons.js';

const box: CSSProperties = { ...surface, ...row, gap: spacing.md, padding: spacing.lg };

const texts: CSSProperties = { ...column, ...fill, gap: spacing.xs };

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
        ...box,
        borderColor: warning ? colors.warning : colors.border,
        backgroundColor: warning ? colors.warningBackground : colors.surface,
      }}
    >
      {icon && <Icon name={icon} size={22} />}
      <view style={texts}>
        <AppText variant="bodyStrong" color={warning ? colors.warning : colors.textPrimary}>{title}</AppText>
        <AppText variant="caption" color={colors.textMuted}>{text}</AppText>
      </view>
    </view>
  );
}
