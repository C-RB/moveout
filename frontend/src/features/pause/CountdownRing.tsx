import type { CSSProperties } from '@lynx-js/types';
import { AppText } from '../../components/AppText.js';
import { centered } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';

const ring: CSSProperties = {
  ...centered,
  width: '168px',
  height: '168px',
  marginTop: spacing.xl,
  borderRadius: radius.pill,
  borderWidth: '8px',
  borderColor: colors.border,
  borderRightColor: colors.accent,
};

export function CountdownRing({ seconds }: { seconds: number }) {
  return (
    <view style={ring}>
      <AppText variant="display">{seconds}</AppText>
      <AppText variant="label" color={colors.accent}>SEGUNDOS</AppText>
    </view>
  );
}
