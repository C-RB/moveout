import { IconButton } from '../../components/IconButton.js';
import { useState } from '@lynx-js/react';

import { exerciseRepository } from '../../api/services.js';
import type { Difficulty, Exercise } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
import { AppText } from '../../components/AppText.js';
import { Card } from '../../components/Card.js';
import { Chip } from '../../components/Chip.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { SectionTitle } from '../../components/SectionTitle.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { useNavigation } from '../../navigation/Navigator.js';
import { colors, spacing } from '../../theme/tokens.js';
import { column, fill, row, spaceBetween } from '../../theme/layout.js';
import { difficultyLabel, workLabel } from './labels.js';

type Filter = 'ALL' | 'DIFFICULTY' | 'CONTEXT' | 'CAMERA';

const filters: { id: Filter; label: string }[] = [
  { id: 'ALL', label: 'Todos' },
  { id: 'DIFFICULTY', label: 'Dificultad' },
  { id: 'CONTEXT', label: 'Contexto' },
  { id: 'CAMERA', label: 'Cámara' },
];

const difficulties: Difficulty[] = ['LOW', 'MEDIUM', 'HIGH'];

function applyFilter(exercises: Exercise[], filter: Filter, difficulty: Difficulty): Exercise[] {
  if (filter === 'CAMERA') return exercises.filter((exercise) => exercise.requiresCamera);
  if (filter === 'DIFFICULTY') return exercises.filter((exercise) => exercise.difficulty === difficulty);
  return exercises;
}

function groupByCategory(exercises: Exercise[]): Map<string, Exercise[]> {
  const groups = new Map<string, Exercise[]>();
  for (const exercise of exercises) {
    groups.set(exercise.categoryLabel, [...(groups.get(exercise.categoryLabel) ?? []), exercise]);
  }
  return groups;
}

function ExerciseCard({ exercise }: { exercise: Exercise }) {
  const { push } = useNavigation();
  return (
    <Card>
      <view style={{ ...spaceBetween, gap: spacing.md }}>
        <view
          bindtap={() => push({ name: 'exerciseDetail', exerciseId: exercise.id })}
          style={{ ...column, ...fill, gap: spacing.xs }}
        >
          <AppText variant="heading">{exercise.name}</AppText>
          <AppText variant="caption">
            {difficultyLabel[exercise.difficulty]} · {exercise.spaceRequired}
          </AppText>
          <AppText variant="label">
            {exercise.sets} series · {workLabel(exercise)}
          </AppText>
        </view>
        <IconButton icon="editDark" background={colors.textPrimary} onTap={() => push({ name: 'exerciseConfig', exerciseId: exercise.id })} />
      </view>
    </Card>
  );
}

export function CatalogScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const [filter, setFilter] = useState<Filter>('ALL');
  const [difficulty, setDifficulty] = useState<Difficulty>('LOW');
  const state = useAsync(() => exerciseRepository.list());

  return (
    <Screen>
      <Header
        title="Catálogo de pausas"
        subtitle="Configura los movimientos que se activarán durante tus pausas automáticas."
      />
      <view style={{ ...row, flexWrap: 'wrap', gap: spacing.sm, paddingLeft: spacing.lg, paddingRight: spacing.lg }}>
        {filters.map((item) => (
          <Chip key={item.id} label={item.label} selected={filter === item.id} onTap={() => setFilter(item.id)} />
        ))}
      </view>
      <Body>
        {filter === 'DIFFICULTY' && (
          <view style={{ ...row, gap: spacing.sm }}>
            {difficulties.map((level) => (
              <Chip key={level} label={difficultyLabel[level]} selected={difficulty === level} onTap={() => setDifficulty(level)} />
            ))}
          </view>
        )}
        {filter === 'CONTEXT' && <AppText variant="caption">Podrás filtrar por contexto cuando existan tus contextos.</AppText>}
        {state.status === 'ready' && applyFilter(state.data, filter, difficulty).length === 0 && (
          <StatusMessage text="No hay ejercicios con este filtro." />
        )}
        {state.status === 'loading' && <StatusMessage text="Cargando ejercicios…" />}
        {state.status === 'error' && <StatusMessage text="No se pudo cargar el catálogo." />}
        {state.status === 'ready' &&
          [...groupByCategory(applyFilter(state.data, filter, difficulty))].map(([category, items]) => (
            <view key={category} style={{ ...column, gap: spacing.md }}>
              <view style={spaceBetween}>
                <SectionTitle>{category}</SectionTitle>
                <AppText variant="caption" color={colors.accent}>
                  {items.length === 1 ? '1 ejercicio' : `${items.length} ejercicios`}
                </AppText>
              </view>
              {items.map((exercise) => (
                <ExerciseCard key={exercise.id} exercise={exercise} />
              ))}
            </view>
          ))}
      </Body>
      <TabBar active="pauses" onSelect={onSelectTab} />
    </Screen>
  );
}
