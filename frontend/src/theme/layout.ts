import type { CSSProperties } from '@lynx-js/types';

import { colors, radius } from './tokens.js';

export const column: CSSProperties = { display: 'flex', flexDirection: 'column' };

export const row: CSSProperties = { display: 'flex', flexDirection: 'row', alignItems: 'center' };

export const spaceBetween: CSSProperties = { ...row, justifyContent: 'space-between' };

export const centered: CSSProperties = { ...column, alignItems: 'center', justifyContent: 'center' };

/** Ocupa el espacio libre. No usar `flex: 1`: en Lynx deja el elemento sin ancho. */
export const fill: CSSProperties = { flexGrow: 1, flexShrink: 1, flexBasis: '0px' };

/** Caja con borde usada por tarjetas, avisos y filas de ajuste. */
export const surface: CSSProperties = {
  borderRadius: radius.large,
  borderWidth: '1px',
  borderColor: colors.border,
  backgroundColor: colors.surface,
};
