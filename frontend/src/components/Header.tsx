import { column, fill, row } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import { IconButton } from './IconButton.js';
import type { IconName } from './icons.js';

interface HeaderProps {
  title: string;
  subtitle?: string;
  /** Si se entrega, muestra el botón para volver. */
  onBack?: () => void;
  trailingIcon?: IconName;
}

export function Header({ title, subtitle, onBack, trailingIcon }: HeaderProps) {
  return (
    <view style={{ ...row, gap: spacing.md, padding: spacing.lg }}>
      {onBack && <IconButton icon="back" background={colors.surface} onTap={onBack} />}
      <view style={{ ...column, ...fill, gap: spacing.xs }}>
        <AppText variant="title">{title}</AppText>
        {subtitle && <AppText variant="caption">{subtitle}</AppText>}
      </view>
      {trailingIcon && <Icon name={trailingIcon} size={22} />}
    </view>
  );
}
