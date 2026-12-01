import { InfoTag } from './InfoTag.js';
import { useEffect, useState } from '@lynx-js/react';

import { exerciseRepository, preferenceRepository } from '../../api/services.js';
import type { ExercisePreference } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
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
import { difficultyLabel } from './labels.js';

interface ExerciseConfigScreenProps {
  exerciseId: string;
  onSelectTab: (tab: TabId) => void;
}

/** Configuración personal del ejercicio: series, tiempos, contextos y exclusión. */
export function ExerciseConfigScreen({ exerciseId, onSelectTab }: ExerciseConfigScreenProps) {
  const { back } = useNavigation();
  const state = useAsync(
    async () => ({
      exercise: await exerciseRepository.get(exerciseId),
      preference: await preferenceRepository.get(exerciseId),
    }),
    [exerciseId],
  );
  const [draft, setDraft] = useState<ExercisePreference | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);

  useEffect(() => {
    if (state.status === 'ready') setDraft(state.data.preference);
  }, [state.status]);

  if (state.status !== 'ready' || !draft) {
    return (
      <Screen>
        <Header title="Configuración de Pausa" onBack={back} />
        <StatusMessage text={state.status === 'error' ? state.message : 'Cargando…'} />
      </Screen>
    );
  }

  const { exercise } = state.data;
  const update = (changes: Partial<ExercisePreference>) => setDraft({ ...draft, ...changes });
  const save = async () => {
    try {
      await preferenceRepository.save(draft);
      back();
    } catch {
      setSaveFailed(true);
    }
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
        <Stepper label="Cantidad de series" value={draft.sets} max={10} onChange={(sets) => update({ sets })} />
        {draft.activeSeconds !== null && (
          <Stepper
            label="Tiempo de ejecución (segundos)"
            value={draft.activeSeconds}
            step={5}
            min={5}
            max={300}
            onChange={(activeSeconds) => update({ activeSeconds })}
          />
        )}
        <Stepper
          label="Tiempo de descanso (segundos)"
          value={draft.restSeconds}
          step={5}
          min={0}
          max={300}
          onChange={(restSeconds) => update({ restSeconds })}
        />

        <SectionTitle>Contextos permitidos</SectionTitle>
        <AppText variant="caption">Podrás elegirlos cuando la app tenga tus contextos.</AppText>

        <Card>
          <view style={spaceBetween}>
            <view style={{ ...column, ...fill }}>
              <AppText>Excluir este ejercicio</AppText>
              <AppText variant="caption">No se mostrará en pausas aleatorias</AppText>
            </view>
            <Toggle value={draft.excluded} onChange={(excluded) => update({ excluded })} />
          </view>
        </Card>
        {saveFailed && (
          <Callout tone="warning" title="No se guardó" text="Revisa la conexión y vuelve a abrir esta pantalla." />
        )}
      </Body>
      <Footer>
        <Button label="Guardar cambios" onTap={save} />
      </Footer>
      <TabBar active="pauses" onSelect={onSelectTab} />
    </Screen>
  );
}
