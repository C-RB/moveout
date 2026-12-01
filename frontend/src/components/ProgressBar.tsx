import { colors, radius } from '../theme/tokens.js';

const HEIGHT = '6px';

/** `value` va de 0 a 1. */
export function ProgressBar({ value }: { value: number }) {
  const percent = Math.max(0, Math.min(1, value)) * 100;
  return (
    <view style={{ height: HEIGHT, borderRadius: radius.pill, backgroundColor: colors.border }}>
      <view style={{ width: `${percent}%`, height: HEIGHT, borderRadius: radius.pill, backgroundColor: colors.accent }} />
    </view>
  );
}
