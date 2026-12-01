import { NavigationProvider, useNavigation } from './navigation/Navigator.js';
import type { TabId } from './components/TabBar.js';
import { AchievementsScreen } from './features/achievements/AchievementsScreen.js';
import { CatalogScreen } from './features/exercises/CatalogScreen.js';
import { ExcludedExercisesScreen } from './features/exercises/ExcludedExercisesScreen.js';
import { ExerciseConfigScreen } from './features/exercises/ExerciseConfigScreen.js';
import { ExerciseDetailScreen } from './features/exercises/ExerciseDetailScreen.js';
import { CompletedScreen } from './features/pause/CompletedScreen.js';
import { ManualPauseScreen } from './features/pause/ManualPauseScreen.js';

function Routes() {
  const { route, reset } = useNavigation();

  // Inicio y Reglas aún no existen; de Perfil solo están los ejercicios excluidos.
  const selectTab = (tab: TabId) => {
    if (tab === 'pauses') reset({ name: 'catalog' });
    if (tab === 'achievements') reset({ name: 'achievements' });
    if (tab === 'profile') reset({ name: 'excludedExercises' });
  };

  switch (route.name) {
    case 'catalog': return <CatalogScreen onSelectTab={selectTab} />;
    case 'exerciseConfig': return <ExerciseConfigScreen exerciseId={route.exerciseId} onSelectTab={selectTab} />;
    case 'exerciseDetail': return <ExerciseDetailScreen exerciseId={route.exerciseId} />;
    case 'excludedExercises': return <ExcludedExercisesScreen onSelectTab={selectTab} />;
    case 'pauseManual': return <ManualPauseScreen exerciseId={route.exerciseId} />;
    case 'pauseCompleted': return <CompletedScreen />;
    case 'achievements': return <AchievementsScreen onSelectTab={selectTab} />;
  }
}

export function App() {
  return (
    <NavigationProvider initial={{ name: 'catalog' }}>
      <Routes />
    </NavigationProvider>
  );
}
