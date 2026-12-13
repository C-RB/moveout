import { useState } from '@lynx-js/react';
import type { CSSProperties } from '@lynx-js/types';

import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { column, row, spaceBetween } from '../../theme/layout.js';
import { colors, sizes, spacing } from '../../theme/tokens.js';
import { NextTrophyCard } from './NextTrophyCard.js';
import { findNextTrophy } from './trophyProgress.js';
import { TrophyTile } from './TrophyTile.js';

const section: CSSProperties = { ...column, gap: spacing.md };

const carousel: CSSProperties = { width: '100%', height: sizes.trophyTile };

const tiles: CSSProperties = { ...row, gap: spacing.sm };

const grid: CSSProperties = { ...tiles, flexWrap: 'wrap' };

interface TrophySectionProps {
  trophies: Trophy[];
  onOpen: (trophy: Trophy) => void;
}

export function TrophySection({ trophies, onOpen }: TrophySectionProps) {
  const [showsAll, setShowsAll] = useState(false);
  const next = findNextTrophy(trophies);
  const items = trophies.map((trophy) => <TrophyTile key={trophy.id} trophy={trophy} onTap={() => onOpen(trophy)} />);

  return (
    <view style={section}>
      {next && <AppText variant="label">PRÓXIMO TROFEO</AppText>}
      {next && <NextTrophyCard trophy={next} onTap={() => onOpen(next)} />}
      <view style={spaceBetween}>
        <AppText variant="label">TROFEOS</AppText>
        <view bindtap={() => setShowsAll((value) => !value)}>
          <AppText variant="caption" color={colors.accent}>{showsAll ? 'Ver menos' : 'Ver todos →'}</AppText>
        </view>
      </view>
      {showsAll ? (
        <view style={grid}>{items}</view>
      ) : (
        <scroll-view scroll-orientation="horizontal" style={carousel}>
          <view style={tiles}>{items}</view>
        </scroll-view>
      )}
    </view>
  );
}
