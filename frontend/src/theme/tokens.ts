// Las medidas llevan unidad porque Lynx lo exige.
export const colors = {
  background: '#0d0d14',
  surface: '#161722',
  border: '#2c2d38',
  accent: '#999bff',
  onAccent: '#0d0d14',
  textPrimary: '#ffffff',
  textSubtle: '#8e91a5',
  textMuted: '#a1a1a1',
  textDisabled: '#66697a',
  warning: '#f5a524',
  warningBackground: '#2a2111',
  danger: '#ff4d4f',
  dangerBackground: '#2a161c',
  backdrop: 'rgba(0, 0, 0, 0.7)',
  control: '#343646',
  purple: '#a855f7',
  purpleBackground: '#2a1a40',
} as const;

export const radius = { small: '6px', medium: '12px', large: '16px', pill: '999px' } as const;

export const spacing = { xs: '4px', sm: '8px', md: '12px', lg: '16px', xl: '24px' } as const;

export const borderWidth = { thin: '1px' } as const;

export const sizes = {
  control: '48px',
  chip: '36px',
  iconButton: '44px',
  stepperButton: '28px',
  trophyTile: '104px',
} as const;
