import { centered } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

export function StatusMessage({ text }: { text: string }) {
  return (
    <view style={{ ...centered, padding: spacing.xl }}>
      <AppText color={colors.textSubtle}>{text}</AppText>
    </view>
  );
}
