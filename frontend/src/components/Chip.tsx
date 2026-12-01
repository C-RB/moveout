import { centered } from '../theme/layout.js';
import { colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

interface ChipProps {
  label: string;
  onTap?: () => void;
  selected?: boolean;
}

export function Chip({ label, selected = false, onTap }: ChipProps) {
  return (
    <view
      bindtap={onTap}
      style={{
        ...centered,
        alignSelf: 'flex-start',
        height: sizes.chip,
        paddingLeft: spacing.lg,
        paddingRight: spacing.lg,
        borderRadius: radius.pill,
        borderWidth: '1px',
        borderColor: selected ? colors.accent : colors.border,
        backgroundColor: selected ? colors.accent : colors.surface,
      }}
    >
      <AppText variant="caption" color={selected ? colors.onAccent : colors.textPrimary}>{label}</AppText>
    </view>
  );
}
