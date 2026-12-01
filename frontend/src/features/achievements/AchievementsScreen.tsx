import { achievementRepository } from '../../api/services.js';
import type { StreakSummary, Trophy, TrophyRarity } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
import { AppText } from '../../components/AppText.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { Body, Screen } from '../../components/Screen.js';
import { SectionTitle } from '../../components/SectionTitle.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { colors, spacing } from '../../theme/tokens.js';
import { column, spaceBetween } from '../../theme/layout.js';

const weekDays = ['L', 'M', 'M', 'J', 'V', 'S', 'D'];

const rarityLabel: Record<TrophyRarity, string> = {
  COMUN: 'COMÚN',
  RARO: 'RARO',
  EPICO: 'ÉPICO',
  SECRETO: 'SECRETO',
};

function StreakCard({ streak }: { streak: StreakSummary }) {
  return (
    <Card>
      <view style={spaceBetween}>
        <AppText variant="bodyStrong">Racha activa: {streak.days} días</AppText>
        {streak.forgivenessAvailable && (
          <AppText variant="label" color={colors.accent}>Perdón de un día</AppText>
        )}
      </view>
      <AppText variant="caption">Un día de descanso no reinicia tu racha. Constancia, no culpa.</AppText>
      <view style={spaceBetween}>
        {weekDays.map((day, index) => (
          <AppText key={index} variant="caption" color={streak.week[index] ? colors.accent : colors.textDisabled}>
            {day}
            {streak.week[index] ? ' ✓' : ''}
          </AppText>
        ))}
      </view>
    </Card>
  );
}

function TrophyCard({ trophy }: { trophy: Trophy }) {
  return (
    <Card>
      <AppText variant="bodyStrong">{trophy.name}</AppText>
      <AppText variant="caption">{trophy.description}</AppText>
      <ProgressBar value={trophy.progress / trophy.target} />
      <view style={spaceBetween}>
        <AppText variant="caption" color={colors.textMuted}>
          {trophy.progress} / {trophy.target}
        </AppText>
        <AppText variant="label" color={colors.accent}>{rarityLabel[trophy.rarity]}</AppText>
      </view>
    </Card>
  );
}

export function AchievementsScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const state = useAsync(async () => ({
    streak: await achievementRepository.streak(),
    trophies: await achievementRepository.trophies(),
  }));

  return (
    <Screen>
      <Header title="Logros y Metas" />
      <Body>
        {state.status === 'loading' && <StatusMessage text="Cargando…" />}
        {state.status === 'error' && <StatusMessage text="No se pudo cargar tu progreso." />}
        {state.status === 'ready' && (
          <view style={{ ...column, gap: spacing.md }}>
            <StreakCard streak={state.data.streak} />
            <SectionTitle>Trofeos</SectionTitle>
            {state.data.trophies.map((trophy) => (
              <TrophyCard key={trophy.id} trophy={trophy} />
            ))}
          </view>
        )}
      </Body>
      <TabBar active="achievements" onSelect={onSelectTab} />
    </Screen>
  );
}
