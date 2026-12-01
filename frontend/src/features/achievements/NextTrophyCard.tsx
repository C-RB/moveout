import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { row, spaceBetween } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { rarityLabel } from './rarity.js';

export function NextTrophyCard({ trophy }: { trophy: Trophy }) {
  const { current, target } = trophy.progress ?? { current: 0, target: 1 };
  return (
    <Card>
      <view style={{ ...row, gap: spacing.sm }}>
        <Icon name="trophy" />
        <AppText variant="heading">{trophy.name}</AppText>
      </view>
      <AppText variant="caption" color={colors.textMuted}>{trophy.condition}</AppText>
      <ProgressBar value={current / target} />
      <view style={spaceBetween}>
        <AppText variant="caption" color={colors.textPrimary}>{current} / {target}</AppText>
        <view style={{ paddingLeft: spacing.sm, paddingRight: spacing.sm, borderRadius: radius.small, borderWidth: '1px', borderColor: colors.accent }}>
          <AppText variant="label" color={colors.accent}>{rarityLabel[trophy.rarity]}</AppText>
        </view>
      </view>
    </Card>
  );
}
