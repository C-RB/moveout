import type { CSSProperties } from '@lynx-js/types';
import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Icon } from '../../components/Icon.js';
import type { IconName } from '../../components/icons.js';
import { centered, surface } from '../../theme/layout.js';
import { colors, sizes, spacing } from '../../theme/tokens.js';

const tile: CSSProperties = {
  ...surface,
  ...centered,
  width: sizes.trophyTile,
  height: sizes.trophyTile,
  gap: spacing.sm,
  padding: spacing.sm,
};

function iconFor(trophy: Trophy): IconName {
  if (!trophy.unlocked) return 'lock';
  return trophy.rarity === 'RARO' ? 'moon' : 'trophy';
}

export function TrophyTile({ trophy }: { trophy: Trophy }) {
  return (
    <view style={tile}>
      <Icon name={iconFor(trophy)} size={26} />
      <AppText variant="label" align="center" color={trophy.unlocked ? colors.textPrimary : colors.textDisabled}>
        {trophy.name ?? 'Secreto'}
      </AppText>
    </view>
  );
}
