import type { CSSProperties } from '@lynx-js/types';

import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Card } from '../../components/Card.js';
import { Icon } from '../../components/Icon.js';
import { LoadStatusScreen } from '../../components/LoadStatusScreen.js';
import { Body, Screen } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { centered, column, fill, row } from '../../theme/layout.js';
import { borderWidth, colors, radius, spacing } from '../../theme/tokens.js';
import { useExercise } from '../exercises/useExercise.js';
import { estimateDurationSeconds } from './estimateDuration.js';
import { formatDuration } from './formatDuration.js';

const TIPS = ['Asegúrate de que pies y cabeza queden visibles.', 'Evita luces brillantes detrás de ti.'];

const alert: CSSProperties = {
  ...row,
  gap: spacing.md,
  padding: spacing.lg,
  borderRadius: radius.medium,
  borderWidth: borderWidth.thin,
  borderColor: colors.danger,
  backgroundColor: colors.dangerBackground,
};

const tipRow: CSSProperties = { ...row, gap: spacing.md };

const tipNumber: CSSProperties = {
  ...centered,
  width: '24px',
  height: '24px',
  borderRadius: radius.pill,
  backgroundColor: colors.control,
};

const tipText: CSSProperties = { ...column, ...fill };

function Tip({ position, text }: { position: number; text: string }) {
  return (
    <view style={tipRow}>
      <view style={tipNumber}>
        <AppText variant="label" color={colors.accent}>{position}</AppText>
      </view>
      <view style={tipText}>
        <AppText variant="caption" color={colors.textMuted}>{text}</AppText>
      </view>
    </view>
  );
}

export function NotDetectedScreen({ exerciseId }: { exerciseId: string }) {
  const { back, push } = useNavigation();
  const state = useExercise(exerciseId);

  if (state.status !== 'ready') return <LoadStatusScreen state={state} />;

  const exercise = state.data;
  return (
    <Screen>
      <Body>
        <Card>
          <view style={alert}>
            <Icon name="warningRed" size={22} />
            <AppText variant="bodyStrong" color={colors.danger}>No te detectamos</AppText>
          </view>
          <AppText variant="bodyStrong" color={colors.accent}>{formatDuration(estimateDurationSeconds(exercise))}</AppText>
          <AppText color={colors.textMuted}>{exercise.steps[0] ?? exercise.name}</AppText>
          <AppText variant="bodyStrong">Corrige esto:</AppText>
          {TIPS.map((tip, index) => (
            <Tip key={tip} position={index + 1} text={tip} />
          ))}
          <Button label="Intentar detección otra vez" onTap={back} />
          <Button label="Continuar sin cámara" variant="secondary" onTap={() => push({ name: 'pauseManual', exerciseId })} />
        </Card>
      </Body>
    </Screen>
  );
}
