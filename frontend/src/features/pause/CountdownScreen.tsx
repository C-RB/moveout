import type { CSSProperties } from '@lynx-js/types';
import { CountdownRing } from './CountdownRing.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Footer, Screen } from '../../components/Screen.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, spacing } from '../../theme/tokens.js';
import { centered, fill } from '../../theme/layout.js';
import { useCountdown } from './useCountdown.js';

const content: CSSProperties = { ...centered, ...fill, gap: spacing.lg, padding: spacing.xl };

const COUNTDOWN_SECONDS = 3;

export function CountdownScreen({ exerciseId }: { exerciseId: string }) {
  const { replace } = useNavigation();
  const start = () => replace({ name: 'pauseCamera', exerciseId });
  const remaining = useCountdown(COUNTDOWN_SECONDS, start);

  return (
    <Screen>
      <view style={content}>
        <AppText color={colors.accent}>Libera tensiones</AppText>
        <AppText variant="title" align="center">Preparando tu espacio…</AppText>
        <AppText variant="caption" align="center">
          Asegúrate de tener al menos 1.5 metros libres a tu alrededor.
        </AppText>
        <CountdownRing seconds={remaining} />
      </view>
      <Footer>
        <Button label="Omitir cuenta atrás" variant="secondary" onTap={start} />
      </Footer>
    </Screen>
  );
}
