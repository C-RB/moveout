import { useExercise } from '../exercises/useExercise.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { ProgressBar } from '../../components/ProgressBar.js';
import { Footer, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { column, row, fill } from '../../theme/layout.js';
import { hasCameraPreview } from './pose/poseService.js';
import { RestCard } from './RestCard.js';
import { useCameraRoutine } from './useCameraRoutine.js';

/** Pausa guiada por cámara. */
export function CameraScreen({ exerciseId }: { exerciseId: string }) {
  const { back, reset } = useNavigation();
  const state = useExercise(exerciseId);
  const exercise = state.status === 'ready' ? state.data : null;
  const { progress, feedback, isPaused, togglePause } = useCameraRoutine(exerciseId, exercise);

  if (!exercise) return <Screen><StatusMessage text="Cargando…" /></Screen>;

  return (
    <Screen>
      <Header title={exercise.name} onBack={back} />
      <view style={{ ...column, ...fill, backgroundColor: colors.surface, padding: spacing.lg, gap: spacing.md }}>
        {hasCameraPreview() && <camera-preview style={{ ...fill, borderRadius: radius.large }} />}
        <Callout title="Instrucción" text={exercise.steps.join(' ')} />
        <Callout
          tone={feedback ? 'warning' : 'info'}
          title="Postura"
          text={feedback ?? exercise.precautions[0] ?? ''}
        />
        {progress.restRemaining > 0 ? (
          <RestCard seconds={progress.restRemaining} nextSet={progress.currentSet} onSkip={progress.skipRest} />
        ) : (
          <Card>
            <AppText variant="caption" color={colors.textMuted}>
              Serie {progress.currentSet} de {exercise.sets}
            </AppText>
            <ProgressBar value={progress.currentSet / exercise.sets} />
            <view style={{ ...row, gap: spacing.md }}>
              <AppText variant="title">
                {progress.reps}/{progress.repsPerSet}
              </AppText>
              <AppText variant="caption">Repeticiones</AppText>
            </view>
          </Card>
        )}
      </view>
      <Footer>
        <Button label={isPaused ? 'Reanudar' : 'Pausar'} onTap={togglePause} />
        {isPaused && <Button label="Terminar pausa" variant="secondary" onTap={() => reset({ name: 'catalog' })} />}
        <AppText variant="label" align="center">Procesamos todo en tu teléfono. No guardamos video.</AppText>
      </Footer>
    </Screen>
  );
}
