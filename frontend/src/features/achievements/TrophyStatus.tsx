import type { CSSProperties } from '@lynx-js/types';

import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Icon } from '../../components/Icon.js';
import { row } from '../../theme/layout.js';
import { borderWidth, colors, radius, spacing } from '../../theme/tokens.js';
import { CheckMark } from './CheckMark.js';

const line: CSSProperties = { ...row, gap: spacing.sm };

const halfDone: CSSProperties = {
  width: '24px',
  height: '24px',
  borderRadius: radius.pill,
  overflow: 'hidden',
  borderWidth: borderWidth.thin,
  borderColor: colors.accent,
};

const half: CSSProperties = { width: '11px', height: '22px', backgroundColor: colors.accent };

function Marker({ trophy }: { trophy: Trophy }) {
  if (trophy.unlocked) return <CheckMark />;
  if (trophy.secret) return <Icon name="lock" size={22} />;
  return (
    <view style={halfDone}>
      <view style={half} />
    </view>
  );
}

function statusLabel(trophy: Trophy): string {
  if (trophy.unlocked) return 'Conseguido';
  return trophy.secret ? 'Bloqueado' : 'En progreso';
}

export function TrophyStatus({ trophy }: { trophy: Trophy }) {
  return (
    <view style={line}>
      <Marker trophy={trophy} />
      <AppText variant="bodyStrong" color={trophy.secret && !trophy.unlocked ? colors.textMuted : colors.accent}>
        {statusLabel(trophy)}
      </AppText>
    </view>
  );
}
