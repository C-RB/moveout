import type { Trophy } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Card } from '../../components/Card.js';
import { colors } from '../../theme/tokens.js';
import { rarityLabel } from './rarity.js';

interface NoTrophiesCardProps {
  next: Trophy | undefined;
  onStartPause: () => void;
}

export function NoTrophiesCard({ next, onStartPause }: NoTrophiesCardProps) {
  return (
    <>
      <Card>
        <AppText variant="heading">Aún no has obtenido trofeos</AppText>
        {next && <AppText variant="bodyStrong" color={colors.accent}>{next.name} · {rarityLabel[next.rarity]}</AppText>}
        {next && <AppText variant="caption">{next.condition}</AppText>}
      </Card>
      <Button label="Comenzar mi primera pausa" onTap={onStartPause} />
    </>
  );
}
