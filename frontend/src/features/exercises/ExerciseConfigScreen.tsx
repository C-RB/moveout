import { AppText } from '../../components/AppText.js';
import { Stepper } from '../../components/Stepper.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { SectionTitle } from '../../components/SectionTitle.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { Toggle } from '../../components/Toggle.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { spacing } from '../../theme/tokens.js';
import { column, fill, row, spaceBetween } from '../../theme/layout.js';
import { InfoTag } from './InfoTag.js';
import { difficultyLabel } from './labels.js';
import { useExerciseConfig } from './useExerciseConfig.js';

interface ExerciseConfigScreenProps {
  exerciseId: string;
  onSelectTab: (tab: TabId) => void;
}

/** Configuración personal del ejercicio: series, tiempos, contextos y exclusión. */
export function ExerciseConfigScreen({ exerciseId, onSelectTab }: ExerciseConfigScreenProps) {
  const { back } = useNavigation();
  const { state, draft, saveFailed, updateDraft, saveDraft } = useExerciseConfig(exerciseId);

  if (state.status !== 'ready' || !draft) {
    return (
      <Screen>
        <Header title="Configuración de Pausa" onBack={back} />
        <StatusMessage text={state.status === 'error' ? state.message : 'Cargando…'} />
      </Screen>
    );
  }

  const { exercise } = state.data;
  const { limits } = exercise;
  const saveAndClose = async () => {
    if (await saveDraft()) back();
  };

  return (
    <Screen>
      <Header title="Configuración de Pausa" subtitle={exercise.name} onBack={back} />
      <Body>
        <SectionTitle>Detalles del ejercicio</SectionTitle>
        <view style={{ ...row, flexWrap: 'wrap', gap: spacing.sm }}>
          <InfoTag label={exercise.categoryLabel} />
          <InfoTag label={difficultyLabel[exercise.difficulty]} />
          <InfoTag label={exercise.requiresCamera ? 'Requiere cámara' : 'No requiere cámara'} />
        </view>

        <SectionTitle>Ajustes</SectionTitle>
        <Stepper
          label="Cantidad de series"
          value={draft.sets}
          min={limits.minSets}
          max={limits.maxSets}
          onChange={(sets) => updateDraft({ sets })}
        />
        {draft.activeSeconds !== null && (
          <Stepper
            label="Tiempo de ejecución (segundos)"
            value={draft.activeSeconds}
            step={5}
            min={limits.minActiveSeconds ?? undefined}
            max={limits.maxActiveSeconds ?? undefined}
            onChange={(activeSeconds) => updateDraft({ activeSeconds })}
          />
        )}
        <Stepper
          label="Tiempo de descanso (segundos)"
          value={draft.restSeconds}
          step={5}
          min={0}
          max={limits.maxRestSeconds}
          onChange={(restSeconds) => updateDraft({ restSeconds })}
        />

        <SectionTitle>Contextos permitidos</SectionTitle>
        <AppText variant="caption">Podrás elegirlos cuando la app tenga tus contextos.</AppText>

        <Card>
          <view style={spaceBetween}>
            <view style={{ ...column, ...fill }}>
              <AppText>Excluir este ejercicio</AppText>
              <AppText variant="caption">No se mostrará en pausas aleatorias</AppText>
            </view>
            <Toggle value={draft.excluded} onChange={(excluded) => updateDraft({ excluded })} />
          </view>
        </Card>
        {saveFailed && (
          <Callout tone="warning" title="No se guardó" text="Revisa la conexión y vuelve a abrir esta pantalla." />
        )}
      </Body>
      <Footer>
        <Button label="Guardar cambios" onTap={saveAndClose} />
      </Footer>
      <TabBar active="pauses" onSelect={onSelectTab} />
    </Screen>
  );
}
