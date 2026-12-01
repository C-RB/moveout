import type { ReactNode } from '@lynx-js/react';

import { column, fill } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';

export function Screen({ children }: { children: ReactNode }) {
  return (
    <view style={{ ...column, width: '100%', height: '100%', backgroundColor: colors.background }}>
      {children}
    </view>
  );
}

export function Body({ children }: { children: ReactNode }) {
  return (
    <scroll-view scroll-orientation="vertical" style={{ ...fill, padding: spacing.lg }}>
      <view style={{ ...column, gap: spacing.md }}>{children}</view>
    </scroll-view>
  );
}

export function Footer({ children }: { children: ReactNode }) {
  return <view style={{ ...column, gap: spacing.sm, padding: spacing.lg }}>{children}</view>;
}
