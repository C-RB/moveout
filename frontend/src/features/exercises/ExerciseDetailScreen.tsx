import { validatorFor } from '../pause/pose/validatorByExercise.js';
import { useExercise } from './useExercise.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { fill, row } from '../../theme/layout.js';
import { colors, spacing } from '../../theme/tokens.js';

export function ExerciseDetailScreen({ exerciseId }: { exerciseId: string }) {
  const { back, push } = useNavigation();
  const state = useExercise(exerciseId);

  if (state.status !== 'ready') {
    return (
      <Screen>
        <Header title="Detalle de ejercicio" onBack={back} />
        <StatusMessage text={state.status === 'error' ? state.message : 'Cargando…'} />
      </Screen>
    );
  }

  const exercise = state.data;
  const usesCamera = exercise.requiresCamera && validatorFor(exerciseId) !== undefined;
  return (
    <Screen>
      <Header title="Detalle de ejercicio" onBack={back} />
      <Body>
        <AppText variant="title">{exercise.name}</AppText>
        <Card>
          <AppText variant="heading">Pasos clave</AppText>
          {exercise.steps.map((step, index) => (
            <view key={step} style={{ ...row, alignItems: 'flex-start', gap: spacing.sm }}>
              <AppText variant="bodyStrong">{index + 1}.</AppText>
              <view style={fill}>
                <AppText variant="caption" color={colors.textMuted}>{step}</AppText>
              </view>
            </view>
          ))}
        </Card>
        {exercise.precautions.map((precaution) => (
          <Callout key={precaution} tone="warning" icon="warning" title="Seguridad" text={precaution} />
        ))}
        <Callout tone="warning" title="Detente si sientes" text={exercise.stopSignals.join(', ')} />
        <Callout title="Espacio necesario" text={exercise.spaceRequired} />
      </Body>
      <Footer>
        {usesCamera && <Button label="Continuar" onTap={() => push({ name: 'pausePreparation', exerciseId })} />}
        <Button
          label={usesCamera ? 'Continuar sin cámara' : 'Continuar'}
          variant={usesCamera ? 'secondary' : 'primary'}
          onTap={() => push({ name: 'pauseManual', exerciseId })}
        />
      </Footer>
    </Screen>
  );
}
