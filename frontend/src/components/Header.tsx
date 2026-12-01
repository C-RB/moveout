import { centered, column, fill, row } from '../theme/layout.js';
import { colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface HeaderProps {
  title: string;
  subtitle?: string;
  /** Si se entrega, muestra la flecha para volver. */
  onBack?: () => void;
}

export function Header({ title, subtitle, onBack }: HeaderProps) {
  return (
    <view style={{ ...row, gap: spacing.md, padding: spacing.lg }}>
      {onBack && (
        <view
          bindtap={onBack}
          style={{
            ...centered,
            width: sizes.iconButton,
            height: sizes.iconButton,
            borderRadius: radius.pill,
            backgroundColor: colors.surface,
          }}
        >
          <AppText variant="heading">‹</AppText>
        </view>
      )}
      <view style={{ ...column, ...fill, gap: spacing.xs }}>
        <AppText variant="title">{title}</AppText>
        {subtitle && <AppText variant="caption">{subtitle}</AppText>}
      </view>
    </view>
  );
}
