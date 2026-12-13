import type { CSSProperties } from '@lynx-js/types';
import type { ReactNode } from '@lynx-js/react';

import { column, fill } from '../theme/layout.js';
import { colors, spacing } from '../theme/tokens.js';

const screen: CSSProperties = { ...column, width: '100%', height: '100%', backgroundColor: colors.background };

const body: CSSProperties = { ...fill, padding: spacing.lg };

const bodyContent: CSSProperties = { ...column, gap: spacing.md };

const footer: CSSProperties = { ...column, gap: spacing.sm, padding: spacing.lg };

export function Screen({ children }: { children: ReactNode }) {
  return (
    <view style={screen}>
      {children}
    </view>
  );
}

export function Body({ children }: { children: ReactNode }) {
  return (
    <scroll-view scroll-orientation="vertical" style={body}>
      <view style={bodyContent}>{children}</view>
    </scroll-view>
  );
}

export function Footer({ children }: { children: ReactNode }) {
  return <view style={footer}>{children}</view>;
}
