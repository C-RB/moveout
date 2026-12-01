import type { CSSProperties } from '@lynx-js/types';

import { centered, surface } from '../theme/layout.js';
import { colors, radius, sizes, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

const tag: CSSProperties = {
  ...surface,
  ...centered,
  flexGrow: 1,
  height: sizes.control,
  paddingLeft: spacing.lg,
  paddingRight: spacing.lg,
  borderRadius: radius.medium,
};

export function InfoTag({ label }: { label: string }) {
  return (
    <view style={tag}>
      <AppText variant="caption" color={colors.textMuted}>{label}</AppText>
    </view>
  );
}
