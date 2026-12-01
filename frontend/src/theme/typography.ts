import type { CSSProperties } from '@lynx-js/types';

import { colors } from './tokens.js';

// Las familias se registran en AppFonts.kt.
const regular = { fontFamily: 'Inter', fontWeight: '400', color: colors.textPrimary } satisfies CSSProperties;
const medium = { ...regular, fontFamily: 'Inter Medium' } satisfies CSSProperties;
const bold = { ...regular, fontWeight: '700' } satisfies CSSProperties;

export const textVariants = {
  display: { ...bold, fontSize: '56px' },
  title: { ...bold, fontSize: '24px' },
  screenName: { ...medium, fontSize: '22px' },
  heading: { ...bold, fontSize: '18px' },
  bodyStrong: { ...bold, fontSize: '14px' },
  body: { ...regular, fontSize: '14px' },
  caption: { ...regular, fontSize: '12px', color: colors.textSubtle },
  label: { ...medium, fontSize: '10px', color: colors.textSubtle },
} satisfies Record<string, CSSProperties>;

export type TextVariant = keyof typeof textVariants;
