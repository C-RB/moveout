import { centered } from '../theme/layout.js';
import { colors, radius, sizes } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface ButtonProps {
  label: string;
  onTap?: () => void;
  variant?: 'primary' | 'secondary';
}

export function Button({ label, onTap, variant = 'primary' }: ButtonProps) {
  const primary = variant === 'primary';
  return (
    <view
      bindtap={onTap}
      style={{
        ...centered,
        height: sizes.control,
        borderRadius: radius.pill,
        borderWidth: primary ? '0px' : '1px',
        borderColor: colors.border,
        backgroundColor: primary ? colors.accent : colors.background,
      }}
    >
      <AppText variant="bodyStrong" color={primary ? colors.onAccent : colors.textPrimary}>{label}</AppText>
    </view>
  );
}
