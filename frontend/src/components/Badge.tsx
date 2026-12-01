import type { CSSProperties } from '@lynx-js/types';

import { borderWidth, colors, radius, spacing } from '../theme/tokens.js';
import { AppText } from './AppText.js';

const base: CSSProperties = { paddingLeft: spacing.sm, paddingRight: spacing.sm, borderRadius: radius.small };

const padded: CSSProperties = { ...base, paddingTop: spacing.xs, paddingBottom: spacing.xs };

const tones = {
  outline: { box: { ...base, borderWidth: borderWidth.thin, borderColor: colors.accent }, text: colors.accent },
  purple: { box: { ...padded, backgroundColor: colors.purpleBackground }, text: colors.purple },
  solid: { box: { ...padded, backgroundColor: colors.surface }, text: colors.textPrimary },
} satisfies Record<string, { box: CSSProperties; text: string }>;

export function Badge({ label, tone }: { label: string; tone: keyof typeof tones }) {
  return (
    <view style={tones[tone].box}>
      <AppText variant="label" color={tones[tone].text}>{label}</AppText>
    </view>
  );
}
