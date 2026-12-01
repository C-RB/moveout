import type { CSSProperties } from '@lynx-js/types';
import { column, fill, row } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import { IconButton } from './IconButton.js';
import type { IconName } from './icons.js';

const header: CSSProperties = { ...row, gap: spacing.md, padding: spacing.lg };

const titles: CSSProperties = { ...column, ...fill, gap: spacing.xs };

interface HeaderProps {
  title: string;
  subtitle?: string;
  onBack?: () => void;
  trailingIcon?: IconName;
}

export function Header({ title, subtitle, onBack, trailingIcon }: HeaderProps) {
  return (
    <view style={header}>
      {onBack && <IconButton icon="back" background={colors.surface} onTap={onBack} />}
      <view style={titles}>
        <AppText variant="title">{title}</AppText>
        {subtitle && <AppText variant="caption">{subtitle}</AppText>}
      </view>
      {trailingIcon && <Icon name={trailingIcon} size={22} />}
    </view>
  );
}
