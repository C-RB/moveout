import { useEffect, useState } from '@lynx-js/react';

import { exerciseRepository, preferenceRepository } from '../../api/services.js';
import type { Exercise } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
import { AppText } from '../../components/AppText.js';
import { Button } from '../../components/Button.js';
import { Card } from '../../components/Card.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { Toggle } from '../../components/Toggle.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, spacing } from '../../theme/tokens.js';
import { column, fill, spaceBetween } from '../../theme/layout.js';

interface ExerciseRow {
  exercise: Exercise;
  excluded: boolean;
}

async function loadRows(): Promise<ExerciseRow[]> {
  const [available, excluded] = await Promise.all([exerciseRepository.list(), exerciseRepository.listExcluded()]);
  const rows = [
    ...available.map((exercise) => ({ exercise, excluded: false })),
    ...excluded.map((exercise) => ({ exercise, excluded: true })),
  ];
  return rows.sort((a, b) => a.exercise.name.localeCompare(b.exercise.name));
}

export function ExcludedExercisesScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const { back } = useNavigation();
  const state = useAsync(loadRows);
  const [rows, setRows] = useState<ExerciseRow[]>([]);

  useEffect(() => {
    if (state.status === 'ready') setRows(state.data);
  }, [state.status]);

  const setExcluded = async ({ exercise }: ExerciseRow, excluded: boolean) => {
    const preference = await preferenceRepository.get(exercise.id);
    await preferenceRepository.save({ ...preference, excluded });
    setRows((current) => current.map((row) => (row.exercise.id === exercise.id ? { ...row, excluded } : row)));
  };

  const reactivateAll = () => rows.filter((row) => row.excluded).forEach((row) => setExcluded(row, false));

  return (
    <Screen>
      <Header title="Ejercicios excluidos" onBack={back} />
      <Body>
        <Card>
          <AppText align="center" color={colors.textSubtle}>Excluye los ejercicios para que no se sugieran en pausas automáticas</AppText>
        </Card>
        {state.status === 'loading' && <StatusMessage text="Cargando…" />}
        {state.status === 'error' && <StatusMessage text={state.message} />}
        {rows.map((item) => (
          <Card
            key={item.exercise.id}
            style={{ borderColor: item.excluded ? colors.danger : colors.border }}
          >
            <view style={spaceBetween}>
              <view style={{ ...column, ...fill, gap: spacing.xs }}>
                <AppText>{item.exercise.name}</AppText>
                <AppText variant="label" color={item.excluded ? colors.danger : colors.textSubtle}>
                  {item.excluded ? 'Excluido' : item.exercise.spaceRequired}
                </AppText>
              </view>
              <Toggle value={!item.excluded} onChange={(suggested) => setExcluded(item, !suggested)} />
            </view>
          </Card>
        ))}
        <Button label="Reactivar Todas las Sugerencias" onTap={reactivateAll} />
      </Body>
      <TabBar active="profile" onSelect={onSelectTab} />
    </Screen>
  );
}
