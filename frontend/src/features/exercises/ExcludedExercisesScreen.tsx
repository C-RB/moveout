import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { ToggleCard } from '../../components/ToggleCard.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, spacing } from '../../theme/tokens.js';
import { useExcludedExercises } from './useExcludedExercises.js';

export function ExcludedExercisesScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const { back } = useNavigation();
  const { state, rows, saveFailed, setExcluded, reactivateAll } = useExcludedExercises();

  return (
    <Screen>
      <Header title="Ejercicios excluidos" onBack={back} />
      <Body>
        <Card>
          <AppText align="center" color={colors.textSubtle}>
            Excluye los ejercicios para que no se sugieran en pausas automáticas
          </AppText>
        </Card>
        {state.status === 'loading' && <StatusMessage text="Cargando…" />}
        {state.status === 'error' && <StatusMessage text={state.message} />}
        {rows.map((item) => (
          <ToggleCard
            key={item.exercise.id}
            value={!item.excluded}
            onChange={(suggested) => setExcluded(item.exercise.id, !suggested)}
            borderColor={item.excluded ? colors.danger : colors.border}
            textGap={spacing.xs}
          >
            <AppText>{item.exercise.name}</AppText>
            <AppText variant="label" color={item.excluded ? colors.danger : colors.textSubtle}>
              {item.excluded ? 'Excluido' : item.exercise.spaceRequired}
            </AppText>
          </ToggleCard>
        ))}
        {saveFailed && <Callout tone="warning" title="No se guardó" text="Revisa la conexión e inténtalo otra vez." />}
        <Button label="Reactivar Todas las Sugerencias" onTap={reactivateAll} />
      </Body>
      <TabBar active="profile" onSelect={onSelectTab} />
    </Screen>
  );
}
