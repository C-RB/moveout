import type { CSSProperties } from '@lynx-js/types';
import type { ReactNode } from '@lynx-js/react';

import { column, surface } from '../theme/layout.js';
import { spacing } from '../theme/tokens.js';

export function Card({ children, style }: { children: ReactNode; style?: CSSProperties }) {
  return <view style={{ ...surface, ...column, gap: spacing.sm, padding: spacing.lg, ...style }}>{children}</view>;
}
