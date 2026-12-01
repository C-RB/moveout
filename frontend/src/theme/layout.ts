import type { CSSProperties } from '@lynx-js/types';

import { borderWidth, colors, radius } from './tokens.js';

export const column: CSSProperties = { display: 'flex', flexDirection: 'column' };

export const row: CSSProperties = { display: 'flex', flexDirection: 'row', alignItems: 'center' };

export const spaceBetween: CSSProperties = { ...row, justifyContent: 'space-between' };

export const centered: CSSProperties = { ...column, alignItems: 'center', justifyContent: 'center' };

// No usar flex: 1, en Lynx deja el elemento sin ancho.
export const fill: CSSProperties = { flexGrow: 1, flexShrink: 1, flexBasis: '0px' };

export const surface: CSSProperties = {
  borderRadius: radius.large,
  borderWidth: borderWidth.thin,
  borderColor: colors.border,
  backgroundColor: colors.surface,
};
