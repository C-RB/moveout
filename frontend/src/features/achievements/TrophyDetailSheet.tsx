import type { CSSProperties } from '@lynx-js/types';
import type { ReactNode } from '@lynx-js/react';

import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Icon } from '../../components/Icon.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { centered, column, fill, row, spaceBetween } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { CheckMark } from './CheckMark.js';
import { rarityLabel } from './rarity.js';
import { emblemIcon } from './trophyIcon.js';
import { TrophyStatus } from './TrophyStatus.js';

const overlay: CSSProperties = { ...column, position: 'absolute', left: '0px', top: '0px', width: '100%', height: '100%' };

const backdrop: CSSProperties = { ...fill, backgroundColor: colors.backdrop };

const sheet: CSSProperties = {
  ...column,
  gap: spacing.md,
  padding: spacing.lg,
  paddingBottom: spacing.xl,
  borderTopLeftRadius: radius.large,
  borderTopRightRadius: radius.large,
  backgroundColor: colors.surface,
};

const topRow: CSSProperties = { ...spaceBetween };

const handle: CSSProperties = { width: '32px', height: '4px', borderRadius: radius.pill, backgroundColor: colors.textMuted };

const heading: CSSProperties = { ...centered, gap: spacing.sm };

const section: CSSProperties = { ...column, gap: spacing.xs };

const completed: CSSProperties = { ...row, gap: spacing.sm };

const closeArea: CSSProperties = { ...centered, width: '32px', height: '32px' };

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <view style={section}>
      <AppText variant="label" color={colors.textMuted}>{title}</AppText>
      {children}
    </view>
  );
}

function HiddenCondition() {
  return (
    <>
      <AppText variant="caption">Todavía no has descubierto este trofeo.</AppText>
      <AppText variant="caption">Algunos logros aparecen cuando cambias la forma en que usas tu teléfono.</AppText>
      <Section title="CÓMO SE CONSIGUE">
        <AppText variant="caption" color={colors.textPrimary}>Condición oculta</AppText>
        <AppText variant="caption">Sigue construyendo mejores hábitos para descubrirlo.</AppText>
      </Section>
    </>
  );
}

function VisibleCondition({ trophy }: { trophy: Trophy }) {
  const { current, target } = trophy.progress ?? { current: 0, target: 1 };
  return (
    <>
      <Section title="CÓMO SE CONSIGUE">
        <AppText variant="caption" color={colors.textPrimary}>{trophy.condition}</AppText>
      </Section>
      <Section title="PROGRESO">
        {trophy.unlocked ? (
          <view style={completed}>
            <CheckMark />
            <AppText variant="bodyStrong" color={colors.accent}>{current} / {target}</AppText>
          </view>
        ) : (
          <>
            <ProgressBar value={current / target} />
            <AppText variant="bodyStrong">{current} / {target}</AppText>
          </>
        )}
      </Section>
    </>
  );
}

export function TrophyDetailSheet({ trophy, onClose }: { trophy: Trophy; onClose: () => void }) {
  const isHidden = trophy.secret && !trophy.unlocked;
  return (
    <view style={overlay}>
      <view bindtap={onClose} style={backdrop} />
      <view style={sheet}>
        <view style={topRow}>
          <view style={closeArea} />
          <view style={handle} />
          <view bindtap={onClose} style={closeArea}>
            <Icon name="close" size={20} />
          </view>
        </view>
        <view style={heading}>
          <Icon name={isHidden ? 'lock' : emblemIcon(trophy)} size={32} />
          <AppText variant="heading" align="center">{trophy.name ?? '???'}</AppText>
          <AppText variant="label" color={isHidden ? colors.textMuted : colors.accent}>{rarityLabel[trophy.rarity]}</AppText>
        </view>
        {isHidden ? <HiddenCondition /> : <VisibleCondition trophy={trophy} />}
        <Section title="ESTADO">
          <TrophyStatus trophy={trophy} />
        </Section>
      </view>
    </view>
  );
}
