import { AppText } from '../../components/AppText.js';
import { colors, radius, spacing } from '../../theme/tokens.js';

export function PrivacyBanner() {
  return (
    <view style={{ padding: spacing.md, borderRadius: radius.medium, borderWidth: '1px', borderColor: colors.accent, backgroundColor: colors.surface }}>
      <AppText variant="caption" color={colors.accent}>
        Privacidad local: Todo se procesa de forma segura en tu teléfono. No guardamos ni enviamos video.
      </AppText>
    </view>
  );
}
