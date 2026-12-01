import { AppText } from '../../components/AppText.js';
import { centered } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';

export function CountdownRing({ seconds }: { seconds: number }) {
  return (
    <view
      style={{
        ...centered,
        width: '168px',
        height: '168px',
        marginTop: spacing.xl,
        borderRadius: radius.pill,
        borderWidth: '8px',
        borderColor: colors.border,
        borderRightColor: colors.accent,
      }}
    >
      <AppText variant="display">{seconds}</AppText>
      <AppText variant="label" color={colors.accent}>SEGUNDOS</AppText>
    </view>
  );
}
