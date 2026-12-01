import type { CSSProperties } from '@lynx-js/types';
import { useEffect } from '@lynx-js/react';

import { useExercise } from '../exercises/useExercise.js';
import { ScreenIntro } from '../../components/ScreenIntro.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { LoadStatusScreen } from '../../components/LoadStatusScreen.js';
import { Card } from '../../components/Card.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors } from '../../theme/tokens.js';
import { estimateDurationSeconds } from './estimateDuration.js';
import { formatClock } from './formatClock.js';
import { RestCard } from './RestCard.js';
import { SetProgress } from './SetProgress.js';
import { useRoutineProgress } from './useRoutineProgress.js';
import { useSetTimer } from './useSetTimer.js';
import type { SetTimer } from './useSetTimer.js';

const centeredCard: CSSProperties = { alignItems: 'center' };

function timerLabel({ isRunning, hasStarted }: SetTimer): string {
  if (isRunning) return 'Pausar';
  return hasStarted ? 'Reanudar' : 'Comenzar serie';
}

export function ManualPauseScreen({ exerciseId }: { exerciseId: string }) {
  const { reset } = useNavigation();
  const state = useExercise(exerciseId);
  const exercise = state.status === 'ready' ? state.data : null;
  const progress = useRoutineProgress(exercise);
  const timer = useSetTimer(exercise?.activeSeconds ?? 0, progress.completeSet);

  useEffect(() => {
    if (progress.isFinished) reset({ name: 'pauseCompleted' });
  }, [progress.isFinished]);

  if (!exercise) return <LoadStatusScreen state={state} />;

  const { activeSeconds } = exercise;
  const isTimed = activeSeconds !== null;
  const isResting = progress.restRemaining > 0;
  return (
    <Screen>
      <Body>
        <ScreenIntro eyebrow="Pausa Manual (Sin Cámara)" title={`Rutina de ${exercise.name}`} />
        <Card style={centeredCard}>
          <AppText variant="caption" color={colors.accent}>{isTimed ? 'Tiempo de la serie' : 'Tiempo Estimado'}</AppText>
          <AppText variant="display">{formatClock(isTimed ? timer.remainingSeconds : estimateDurationSeconds(exercise))}</AppText>
          <AppText variant="caption">
            {isTimed ? 'Mantén el movimiento hasta que llegue a cero' : 'Realiza las repeticiones a tu propio ritmo'}
          </AppText>
        </Card>
        <SetProgress
          currentSet={progress.currentSet}
          totalSets={exercise.sets}
          goal={isTimed ? `Meta: ${activeSeconds} s` : `Meta: ${progress.repsPerSet} Reps`}
          value={isTimed ? 1 - timer.remainingSeconds / activeSeconds : progress.reps / progress.repsPerSet}
        />
        {isResting && (
          <RestCard seconds={progress.restRemaining} nextSet={progress.currentSet} onSkip={progress.skipRest} />
        )}
        {exercise.steps[0] && <Callout icon="flame" title="¡Tú tienes el control!" text={exercise.steps[0]} />}
      </Body>
      <Footer>
        {!isTimed && <Button label="Marcar repetición (+1)" onTap={progress.addRep} />}
        {isTimed && !isResting && <Button label={timerLabel(timer)} onTap={timer.toggle} />}
        <Button label="Terminar Pausa" variant="secondary" onTap={() => reset({ name: 'catalog' })} />
      </Footer>
    </Screen>
  );
}
