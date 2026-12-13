import { streakRepository, trophyRepository } from '../../api/services.js';
import type { Trophy } from '../../api/types.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { useAsync } from '../../hooks/useAsync.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { NoTrophiesCard } from './NoTrophiesCard.js';
import { StreakCard } from './StreakCard.js';
import { TrophyDetailSheet } from './TrophyDetailSheet.js';
import { findNextTrophy } from './trophyProgress.js';
import { TrophySection } from './TrophySection.js';

interface AchievementsScreenProps {
  /** Trofeo cuyo detalle está abierto. */
  trophyId?: string;
  onSelectTab: (tab: TabId) => void;
}

export function AchievementsScreen({ trophyId, onSelectTab }: AchievementsScreenProps) {
  const { push, back, reset } = useNavigation();
  const state = useAsync(async () => ({
    streak: await streakRepository.get(),
    trophies: await trophyRepository.list(),
  }));
  const trophies = state.status === 'ready' ? state.data.trophies : [];
  const selected = trophies.find((trophy) => trophy.id === trophyId);
  // El detalle es una ruta para que el botón atrás de Android lo cierre.
  const openTrophy = (trophy: Trophy) => push({ name: 'achievements', trophyId: trophy.id });

  return (
    <Screen>
      <Header title="Logros y Metas" trailingIcon="trophy" />
      <Body>
        {state.status === 'loading' && <StatusMessage text="Cargando…" />}
        {state.status === 'error' && <StatusMessage text="No se pudo cargar tu progreso." />}
        {state.status === 'ready' && <StreakCard streak={state.data.streak} />}
        {state.status === 'ready' &&
          (trophies.some((trophy) => trophy.unlocked) ? (
            <TrophySection trophies={trophies} onOpen={openTrophy} />
          ) : (
            <NoTrophiesCard next={findNextTrophy(trophies)} onStartPause={() => reset({ name: 'catalog' })} />
          ))}
      </Body>
      <TabBar active="achievements" onSelect={onSelectTab} />
      {selected && <TrophyDetailSheet trophy={selected} onClose={back} />}
    </Screen>
  );
}
