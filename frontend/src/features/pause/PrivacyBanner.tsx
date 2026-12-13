import type { CSSProperties } from '@lynx-js/types';
import { AppText } from '../../components/AppText.js';
import { borderWidth, colors, radius, spacing } from '../../theme/tokens.js';

const banner: CSSProperties = {
  padding: spacing.md,
  borderRadius: radius.medium,
  borderWidth: borderWidth.thin,
  borderColor: colors.accent,
  backgroundColor: colors.surface,
};

export function PrivacyBanner() {
  return (
    <view style={banner}>
      <AppText variant="caption" color={colors.accent}>
        Privacidad local: Todo se procesa de forma segura en tu teléfono. No guardamos ni enviamos video.
      </AppText>
    </view>
  );
}
