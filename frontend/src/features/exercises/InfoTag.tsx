import { AppText } from '../../components/AppText.js';
import { centered, surface } from '../../theme/layout.js';
import { colors, radius, sizes, spacing } from '../../theme/tokens.js';

/** Dato del ejercicio que se muestra pero no se puede tocar. */
export function InfoTag({ label }: { label: string }) {
  return (
    <view style={{ ...surface, ...centered, flexGrow: 1, height: sizes.control, paddingLeft: spacing.lg, paddingRight: spacing.lg, borderRadius: radius.medium }}>
      <AppText variant="caption" color={colors.textMuted}>{label}</AppText>
    </view>
  );
}
