import { centered } from '../theme/layout.js';
import { colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import type { IconName } from './icons.js';

interface ButtonProps {
  label: string;
  onTap?: () => void;
  variant?: 'primary' | 'secondary';
  icon?: IconName;
}

export function Button({ label, onTap, variant = 'primary', icon }: ButtonProps) {
  const primary = variant === 'primary';
  return (
    <view
      bindtap={onTap}
      style={{
        ...centered,
        flexDirection: 'row',
        gap: spacing.sm,
        height: sizes.control,
        borderRadius: radius.pill,
        borderWidth: primary ? '0px' : '1px',
        borderColor: colors.border,
        backgroundColor: primary ? colors.accent : colors.background,
      }}
    >
      {icon && <Icon name={icon} size={16} />}
      <AppText variant="bodyStrong" color={primary ? colors.onAccent : colors.textPrimary}>{label}</AppText>
    </view>
  );
}
