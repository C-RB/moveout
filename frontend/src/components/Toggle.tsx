import type { CSSProperties } from '@lynx-js/types';
import { column } from '../theme/layout.js';
import { colors, radius } from '../theme/tokens.js';

const track: CSSProperties = {
  ...column,
  width: '48px',
  height: '28px',
  padding: '3px',
  borderRadius: radius.pill,
};

const knob: CSSProperties = { width: '22px', height: '22px', borderRadius: radius.pill };

interface ToggleProps {
  value: boolean;
  onChange: (value: boolean) => void;
}

export function Toggle({ value, onChange }: ToggleProps) {
  return (
    <view
      bindtap={() => onChange(!value)}
      style={{
        ...track,
        backgroundColor: value ? colors.accent : colors.border,
        alignItems: value ? 'flex-end' : 'flex-start',
      }}
    >
      <view style={{ ...knob, backgroundColor: value ? colors.onAccent : colors.textPrimary }} />
    </view>
  );
}
