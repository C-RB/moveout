import type { CSSProperties } from '@lynx-js/types';
import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Badge } from '../../components/Badge.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { row, spaceBetween } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';
import { rarityLabel } from './rarity.js';

const heading: CSSProperties = { ...row, gap: spacing.sm };

export function NextTrophyCard({ trophy, onTap }: { trophy: Trophy; onTap: () => void }) {
  const { current, target } = trophy.progress ?? { current: 0, target: 1 };
  return (
    <view bindtap={onTap}>
      <Card>
        <view style={heading}>
          <Icon name="trophy" />
          <AppText variant="heading">{trophy.name}</AppText>
        </view>
        <AppText variant="caption" color={colors.textMuted}>{trophy.condition}</AppText>
        <ProgressBar value={current / target} />
        <view style={spaceBetween}>
          <AppText variant="caption" color={colors.textPrimary}>{current} / {target}</AppText>
          <Badge label={rarityLabel[trophy.rarity]} tone="outline" />
        </view>
      </Card>
    </view>
  );
}
