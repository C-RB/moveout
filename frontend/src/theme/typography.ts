import type { CSSProperties } from '@lynx-js/types';

import { colors } from './tokens.js';

/** Únicos estilos de texto de la app; el color de cada uno se puede cambiar con `color`. */
export const textVariants = {
  display: { fontSize: '56px', fontWeight: '700', color: colors.textPrimary },
  title: { fontSize: '24px', fontWeight: '700', color: colors.textPrimary },
  screenName: { fontSize: '22px', fontWeight: '500', color: colors.textPrimary },
  heading: { fontSize: '18px', fontWeight: '700', color: colors.textPrimary },
  bodyStrong: { fontSize: '14px', fontWeight: '700', color: colors.textPrimary },
  body: { fontSize: '14px', fontWeight: '400', color: colors.textPrimary },
  caption: { fontSize: '12px', fontWeight: '400', color: colors.textSubtle },
  label: { fontSize: '10px', fontWeight: '500', color: colors.textSubtle },
} satisfies Record<string, CSSProperties>;

export type TextVariant = keyof typeof textVariants;
