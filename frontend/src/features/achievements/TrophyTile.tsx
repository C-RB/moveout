import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Icon } from '../../components/Icon.js';
import type { IconName } from '../../components/icons.js';
import { centered, surface } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';

function iconFor(trophy: Trophy): IconName {
  if (!trophy.unlocked) return 'lock';
  return trophy.rarity === 'RARO' ? 'moon' : 'trophy';
}

export function TrophyTile({ trophy }: { trophy: Trophy }) {
  return (
    <view style={{ ...surface, ...centered, width: '104px', height: '104px', gap: spacing.sm, padding: spacing.sm }}>
      <Icon name={iconFor(trophy)} size={26} />
      <AppText variant="label" align="center" color={trophy.unlocked ? colors.textPrimary : colors.textDisabled}>
        {trophy.name ?? 'Secreto'}
      </AppText>
    </view>
  );
}
