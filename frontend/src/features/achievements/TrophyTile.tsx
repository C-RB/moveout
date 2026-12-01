import type { CSSProperties } from '@lynx-js/types';

import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Icon } from '../../components/Icon.js';
import { centered, surface } from '../../theme/layout.js';
import { colors, sizes, spacing } from '../../theme/tokens.js';
import { emblemIcon } from './trophyIcon.js';

const tile: CSSProperties = {
  ...surface,
  ...centered,
  width: sizes.trophyTile,
  height: sizes.trophyTile,
  gap: spacing.sm,
  padding: spacing.sm,
};

export function TrophyTile({ trophy, onTap }: { trophy: Trophy; onTap: () => void }) {
  return (
    <view bindtap={onTap} style={tile}>
      <Icon name={trophy.unlocked ? emblemIcon(trophy) : 'lock'} size={26} />
      <AppText variant="label" align="center" color={trophy.unlocked ? colors.textPrimary : colors.textDisabled}>
        {trophy.name ?? 'Secreto'}
      </AppText>
    </view>
  );
}
