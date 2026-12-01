import type { CSSProperties } from '@lynx-js/types';

import { colors, radius } from '../theme/tokens.js';

const bar: CSSProperties = { height: '6px', borderRadius: radius.pill };

const track: CSSProperties = { ...bar, backgroundColor: colors.border };

const filled: CSSProperties = { ...bar, backgroundColor: colors.accent };

// value va de 0 a 1.
export function ProgressBar({ value }: { value: number }) {
  const percent = Math.max(0, Math.min(1, value)) * 100;
  return (
    <view style={track}>
      <view style={{ ...filled, width: `${percent}%` }} />
    </view>
  );
}
