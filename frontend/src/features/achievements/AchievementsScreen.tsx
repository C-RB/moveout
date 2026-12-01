import type { CSSProperties } from '@lynx-js/types';
import { streakRepository, trophyRepository } from '../../api/services.js';
import type { Trophy } from '../../api/types.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { AppText } from '../../components/AppText.js';
import { useAsync } from '../../hooks/useAsync.js';
import { column, row } from '../../theme/layout.js';
import { sizes, spacing } from '../../theme/tokens.js';
import { NextTrophyCard } from './NextTrophyCard.js';
import { StreakCard } from './StreakCard.js';
import { TrophyTile } from './TrophyTile.js';

const section: CSSProperties = { ...column, gap: spacing.md };

const carousel: CSSProperties = { width: '100%', height: sizes.trophyTile };

const tiles: CSSProperties = { ...row, gap: spacing.sm };

function progressRatio(trophy: Trophy): number {
  return trophy.progress ? trophy.progress.current / trophy.progress.target : 0;
}

function findNextTrophy(trophies: Trophy[]): Trophy | undefined {
  return trophies
    .filter((trophy) => !trophy.unlocked && !trophy.secret)
    .sort((a, b) => progressRatio(b) - progressRatio(a))[0];
}

function Trophies({ trophies }: { trophies: Trophy[] }) {
  const next = findNextTrophy(trophies);
  return (
    <view style={section}>
      {next && <AppText variant="label">PRÓXIMO TROFEO</AppText>}
      {next && <NextTrophyCard trophy={next} />}
      <AppText variant="label">TROFEOS</AppText>
      {trophies.length === 0 && <StatusMessage text="Todavía no hay trofeos disponibles." />}
      <scroll-view scroll-orientation="horizontal" style={carousel}>
        <view style={tiles}>
          {trophies.map((trophy) => (
            <TrophyTile key={trophy.id} trophy={trophy} />
          ))}
        </view>
      </scroll-view>
    </view>
  );
}

export function AchievementsScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const state = useAsync(async () => ({
    streak: await streakRepository.get(),
    trophies: await trophyRepository.list(),
  }));

  return (
    <Screen>
      <Header title="Logros y Metas" trailingIcon="trophy" />
      <Body>
        {state.status === 'loading' && <StatusMessage text="Cargando…" />}
        {state.status === 'error' && <StatusMessage text="No se pudo cargar tu progreso." />}
        {state.status === 'ready' && <StreakCard streak={state.data.streak} />}
        {state.status === 'ready' && <Trophies trophies={state.data.trophies} />}
      </Body>
      <TabBar active="achievements" onSelect={onSelectTab} />
    </Screen>
  );
}
