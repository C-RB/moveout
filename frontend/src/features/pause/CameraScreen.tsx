import type { CSSProperties } from '@lynx-js/types';

import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { IconButton } from '../../components/IconButton.js';
import { LoadStatusScreen } from '../../components/LoadStatusScreen.js';
import { Screen } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { column, fill, row } from '../../theme/layout.js';
import { colors, radius, spacing } from '../../theme/tokens.js';
import { useExercise } from '../exercises/useExercise.js';
import { hasCameraPreview } from './pose/poseService.js';
import { RestCard } from './RestCard.js';
import { SessionPanel } from './SessionPanel.js';
import { useCameraRoutine } from './useCameraRoutine.js';

const FULL: CSSProperties = { position: 'absolute', left: '0px', top: '0px', width: '100%', height: '100%' };

const alertBox: CSSProperties = {
  ...row,
  alignSelf: 'center',
  gap: spacing.sm,
  padding: spacing.md,
  borderRadius: radius.medium,
  backgroundColor: colors.warningBackground,
};

const topBar: CSSProperties = { ...row, gap: spacing.md, padding: spacing.lg };

const stage: CSSProperties = { ...fill, backgroundColor: colors.surface };

const overlay: CSSProperties = { ...FULL, ...column, justifyContent: 'space-between', padding: spacing.lg };

const panels: CSSProperties = { ...column, gap: spacing.sm };

const controls: CSSProperties = { ...column, gap: spacing.sm, padding: spacing.lg };

function PostureAlert({ text }: { text: string }) {
  return (
    <view style={alertBox}>
      <Icon name="warningLight" size={18} />
      <AppText variant="bodyStrong">{text}</AppText>
    </view>
  );
}

export function CameraScreen({ exerciseId }: { exerciseId: string }) {
  const { back, reset } = useNavigation();
  const state = useExercise(exerciseId);
  const exercise = state.status === 'ready' ? state.data : null;
  const { progress, feedback, isPaused, togglePause } = useCameraRoutine(exerciseId, exercise);

  if (!exercise) return <LoadStatusScreen state={state} />;

  return (
    <Screen>
      <view style={topBar}>
        <IconButton icon="close" background={colors.surface} onTap={back} />
        <view style={fill}>
          <AppText variant="heading">{exercise.name}</AppText>
        </view>
      </view>
      <view style={stage}>
        {hasCameraPreview() && <camera-preview style={FULL} />}
        <view style={overlay}>
          {feedback ? <PostureAlert text={feedback} /> : <view />}
          <view style={panels}>
            <Card>
              <AppText variant="bodyStrong" color={colors.accent}>Instrucción</AppText>
              <AppText>{exercise.steps.join(' ')}</AppText>
            </Card>
            {progress.restRemaining > 0 ? (
              <RestCard seconds={progress.restRemaining} nextSet={progress.currentSet} onSkip={progress.skipRest} />
            ) : (
              <SessionPanel progress={progress} totalSets={exercise.sets} secondsPerRep={exercise.secondsPerRep ?? 0} />
            )}
          </view>
        </view>
      </view>
      <view style={controls}>
        <Button label={isPaused ? 'Reanudar' : 'Pausar'} icon={isPaused ? undefined : 'pauseDark'} onTap={togglePause} />
        {isPaused && <Button label="Terminar pausa" variant="secondary" onTap={() => reset({ name: 'catalog' })} />}
        <AppText variant="label" align="center">Procesamos todo en tu teléfono. No guardamos video.</AppText>
      </view>
    </Screen>
  );
}
