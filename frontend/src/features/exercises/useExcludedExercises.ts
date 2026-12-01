import { useEffect, useState } from '@lynx-js/react';

import { exerciseRepository, preferenceRepository } from '../../api/services.js';
import type { Exercise } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';

export interface ExclusionRow {
  exercise: Exercise;
  excluded: boolean;
}

async function loadRows(): Promise<ExclusionRow[]> {
  const [available, excluded] = await Promise.all([exerciseRepository.list(), exerciseRepository.listExcluded()]);
  const rows = [
    ...available.map((exercise) => ({ exercise, excluded: false })),
    ...excluded.map((exercise) => ({ exercise, excluded: true })),
  ];
  return rows.sort((first, second) => first.exercise.name.localeCompare(second.exercise.name));
}

async function saveExclusion(exerciseId: string, excluded: boolean): Promise<void> {
  const preference = await preferenceRepository.get(exerciseId);
  await preferenceRepository.save({ ...preference, excluded });
}

export function useExcludedExercises() {
  const state = useAsync(loadRows);
  const [rows, setRows] = useState<ExclusionRow[]>([]);
  const [saveFailed, setSaveFailed] = useState(false);

  useEffect(() => {
    if (state.status === 'ready') setRows(state.data);
  }, [state.status]);

  const setExcluded = async (exerciseId: string, excluded: boolean) => {
    setSaveFailed(false);
    try {
      await saveExclusion(exerciseId, excluded);
      setRows((current) => current.map((row) => (row.exercise.id === exerciseId ? { ...row, excluded } : row)));
    } catch {
      setSaveFailed(true);
    }
  };

  const reactivateAll = () => {
    rows.filter((row) => row.excluded).forEach((row) => setExcluded(row.exercise.id, false));
  };

  return { state, rows, saveFailed, setExcluded, reactivateAll };
}
