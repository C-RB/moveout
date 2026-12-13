import type { CSSProperties } from '@lynx-js/types';
import { centered } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

const message: CSSProperties = { ...centered, padding: spacing.xl };

export function StatusMessage({ text }: { text: string }) {
  return (
    <view style={message}>
      <AppText color={colors.textSubtle}>{text}</AppText>
    </view>
  );
}
