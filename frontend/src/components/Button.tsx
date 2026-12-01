import type { CSSProperties } from '@lynx-js/types';
import { centered } from '../theme/layout.js';
import { borderWidth, colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';
import { Icon } from './Icon.js';
import type { IconName } from './icons.js';

const base: CSSProperties = {
  ...centered,
  flexDirection: 'row',
  gap: spacing.sm,
  height: sizes.control,
  borderRadius: radius.pill,
  borderColor: colors.border,
};

const variants = {
  primary: { ...base, borderWidth: '0px', backgroundColor: colors.accent },
  secondary: { ...base, borderWidth: borderWidth.thin, backgroundColor: colors.background },
} satisfies Record<string, CSSProperties>;

interface ButtonProps {
  label: string;
  onTap?: () => void;
  variant?: 'primary' | 'secondary';
  icon?: IconName;
}

export function Button({ label, onTap, variant = 'primary', icon }: ButtonProps) {
  const primary = variant === 'primary';
  return (
    <view bindtap={onTap} style={variants[variant]}>
      {icon && <Icon name={icon} size={16} />}
      <AppText variant="bodyStrong" color={primary ? colors.onAccent : colors.textPrimary}>{label}</AppText>
    </view>
  );
}
