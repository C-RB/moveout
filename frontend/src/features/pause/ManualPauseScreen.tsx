import { useEffect } from '@lynx-js/react';

import { useExercise } from '../exercises/useExercise.js';
import { ScreenIntro } from '../../components/ScreenIntro.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Card } from '../../components/Card.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors } from '../../theme/tokens.js';
import { spaceBetween } from '../../theme/layout.js';
import { estimateDurationSeconds } from './estimateDuration.js';
import { RestCard } from './RestCard.js';
import { useRoutineProgress } from './useRoutineProgress.js';

function formatTime(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

export function ManualPauseScreen({ exerciseId }: { exerciseId: string }) {
  const { reset } = useNavigation();
  const state = useExercise(exerciseId);
  const exercise = state.status === 'ready' ? state.data : null;
  const progress = useRoutineProgress(exercise);

  useEffect(() => {
    if (progress.isFinished) reset({ name: 'pauseCompleted' });
  }, [progress.isFinished]);

  if (!exercise) return <Screen><StatusMessage text="Cargando…" /></Screen>;

  const estimatedSeconds = estimateDurationSeconds(exercise);
  return (
    <Screen>
      <Body>
        <ScreenIntro eyebrow="Pausa Manual (Sin Cámara)" title={`Rutina de ${exercise.name}`} />
        <Card style={{ alignItems: 'center' }}>
          <AppText variant="caption" color={colors.accent}>Tiempo Estimado</AppText>
          <AppText variant="display">{formatTime(estimatedSeconds)}</AppText>
          <AppText variant="caption">Realiza las repeticiones a tu propio ritmo</AppText>
        </Card>
        <view style={spaceBetween}>
          <AppText variant="caption" color={colors.textMuted}>
            Serie {progress.currentSet} de {exercise.sets}
          </AppText>
          <AppText variant="caption" color={colors.accent}>Meta: {progress.repsPerSet} Reps</AppText>
        </view>
        <ProgressBar value={progress.reps / progress.repsPerSet} />
        {progress.restRemaining > 0 && (
          <RestCard seconds={progress.restRemaining} nextSet={progress.currentSet} onSkip={progress.skipRest} />
        )}
        {exercise.steps[0] && <Callout icon="flame" title="¡Tú tienes el control!" text={exercise.steps[0]} />}
      </Body>
      <Footer>
        <Button label="Marcar repetición (+1)" onTap={progress.addRep} />
        <Button label="Terminar Pausa" variant="secondary" onTap={() => reset({ name: 'catalog' })} />
      </Footer>
    </Screen>
  );
}
