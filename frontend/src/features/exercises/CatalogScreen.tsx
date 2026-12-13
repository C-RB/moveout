import { useState } from '@lynx-js/react';
import type { CSSProperties } from '@lynx-js/types';

import { exerciseRepository } from '../../api/services.js';
import type { Difficulty } from '../../api/types.js';
import { AppText } from '../../components/AppText.js';
import { Chip } from '../../components/Chip.js';
import { Header } from '../../components/Header.js';
import { Body, Screen } from '../../components/Screen.js';
import { StatusMessage } from '../../components/StatusMessage.js';
import { TabBar } from '../../components/TabBar.js';
import type { TabId } from '../../components/TabBar.js';
import { useAsync } from '../../hooks/useAsync.js';
import { row } from '../../theme/layout.js';
import { spacing } from '../../theme/tokens.js';
import { catalogFilters, filterExercises, groupByCategory } from './catalogFilters.js';
import type { CatalogFilterId } from './catalogFilters.js';
import { CategorySection } from './CategorySection.js';
import { difficultyLabel } from './labels.js';

const DIFFICULTIES: Difficulty[] = ['LOW', 'MEDIUM', 'HIGH'];

const difficultyBar: CSSProperties = { ...row, gap: spacing.sm };

const filterBar: CSSProperties = {
  ...row,
  flexWrap: 'wrap',
  gap: spacing.sm,
  paddingLeft: spacing.lg,
  paddingRight: spacing.lg,
};

export function CatalogScreen({ onSelectTab }: { onSelectTab: (tab: TabId) => void }) {
  const [filter, setFilter] = useState<CatalogFilterId>('ALL');
  const [difficulty, setDifficulty] = useState<Difficulty>('LOW');
  const state = useAsync(() => exerciseRepository.list());
  const visible = state.status === 'ready' ? filterExercises(state.data, filter, difficulty) : [];

  return (
    <Screen>
      <Header
        title="Catálogo de pausas"
        subtitle="Configura los movimientos que se activarán durante tus pausas automáticas."
      />
      <view style={filterBar}>
        {catalogFilters.map((item) => (
          <Chip key={item.id} label={item.label} selected={filter === item.id} onTap={() => setFilter(item.id)} />
        ))}
      </view>
      <Body>
        {filter === 'DIFFICULTY' && (
          <view style={difficultyBar}>
            {DIFFICULTIES.map((level) => (
              <Chip
                key={level}
                label={difficultyLabel[level]}
                selected={difficulty === level}
                onTap={() => setDifficulty(level)}
              />
            ))}
          </view>
        )}
        {filter === 'CONTEXT' && (
          <AppText variant="caption">Podrás filtrar por contexto cuando existan tus contextos.</AppText>
        )}
        {state.status === 'loading' && <StatusMessage text="Cargando ejercicios…" />}
        {state.status === 'error' && <StatusMessage text="No se pudo cargar el catálogo." />}
        {state.status === 'ready' && visible.length === 0 && <StatusMessage text="No hay ejercicios con este filtro." />}
        {groupByCategory(visible).map(([category, exercises]) => (
          <CategorySection key={category} category={category} exercises={exercises} />
        ))}
      </Body>
      <TabBar active="pauses" onSelect={onSelectTab} />
    </Screen>
  );
}
