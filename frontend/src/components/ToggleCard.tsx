import type { ReactNode } from '@lynx-js/react';

import { column, fill, spaceBetween } from '../theme/layout.js';
import { Card } from './Card.js';
import { Toggle } from './Toggle.js';

interface ToggleCardProps {
  value: boolean;
  onChange: (value: boolean) => void;
  borderColor?: string;
  textGap?: string;
  children: ReactNode;
}

export function ToggleCard({ value, onChange, borderColor, textGap, children }: ToggleCardProps) {
  return (
    <Card style={borderColor ? { borderColor } : undefined}>
      <view style={spaceBetween}>
        <view style={{ ...column, ...fill, gap: textGap }}>{children}</view>
        <Toggle value={value} onChange={onChange} />
      </view>
    </Card>
  );
}
