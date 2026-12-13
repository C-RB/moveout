import type { CSSProperties } from '@lynx-js/types';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Card } from '../../components/Card.js';
import { colors } from '../../theme/tokens.js';

const centeredCard: CSSProperties = { alignItems: 'center' };

const fullWidth: CSSProperties = { alignSelf: 'stretch' };

interface RestCardProps {
  seconds: number;
  nextSet: number;
  onSkip: () => void;
}

export function RestCard({ seconds, nextSet, onSkip }: RestCardProps) {
  return (
    <Card style={centeredCard}>
      <AppText variant="caption" color={colors.accent}>Descansa antes de la serie {nextSet}</AppText>
      <AppText variant="display">{seconds}</AppText>
      <view style={fullWidth}>
        <Button label="Saltar descanso" variant="secondary" onTap={onSkip} />
      </view>
    </Card>
  );
}
