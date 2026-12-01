import type { CSSProperties } from '@lynx-js/types';
import { AppText } from '../../components/AppText.js';
import { Stepper } from '../../components/Stepper.js';
import { Button } from '../../components/Button.js';
import { Callout } from '../../components/Callout.js';
import { Header } from '../../components/Header.js';
import { InfoTag } from '../../components/InfoTag.js';
import { LoadStatusScreen } from '../../components/LoadStatusScreen.js';
import { Body, Footer, Screen } from '../../components/Screen.js';
import { SectionTitle } from '../../components/SectionTitle.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { ToggleCard } from '../../components/ToggleCard.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { spacing } from '../../theme/tokens.js';
import { row } from '../../theme/layout.js';
import { difficultyLabel } from './labels.js';
import { useExerciseConfig } from './useExerciseConfig.js';

const tags: CSSProperties = { ...row, flexWrap: 'wrap', gap: spacing.sm };

interface ExerciseConfigScreenProps {
  exerciseId: string;
  onSelectTab: (tab: TabId) => void;
}

export function ExerciseConfigScreen({ exerciseId, onSelectTab }: ExerciseConfigScreenProps) {
  const { back } = useNavigation();
  const { state, draft, saveFailed, updateDraft, saveDraft } = useExerciseConfig(exerciseId);

  if (state.status !== 'ready' || !draft) {
    return <LoadStatusScreen state={state} title="Configuración de Pausa" onBack={back} />;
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
        <view style={tags}>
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

        <ToggleCard value={draft.excluded} onChange={(excluded) => updateDraft({ excluded })}>
          <AppText>Excluir este ejercicio</AppText>
          <AppText variant="caption">No se mostrará en pausas aleatorias</AppText>
        </ToggleCard>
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
