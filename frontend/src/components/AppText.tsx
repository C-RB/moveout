import type { CSSProperties } from '@lynx-js/types';
import type { ReactNode } from '@lynx-js/react';

import { textVariants } from '../theme/typography.js';
import type { TextVariant } from '../theme/typography.js';

interface AppTextProps {
  variant?: TextVariant;
  color?: string;
  align?: CSSProperties['textAlign'];
  children: ReactNode;
}

export function AppText({ variant = 'body', color, align, children }: AppTextProps) {
  const base = textVariants[variant];
  return <text style={{ ...base, color: color ?? base.color, textAlign: align ?? 'left' }}>{children}</text>;
}
