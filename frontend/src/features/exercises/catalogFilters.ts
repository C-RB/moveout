import type { Difficulty, Exercise } from '../../api/types.js';

export type CatalogFilterId = 'ALL' | 'DIFFICULTY' | 'CONTEXT' | 'CAMERA';

export const catalogFilters: { id: CatalogFilterId; label: string }[] = [
  { id: 'ALL', label: 'Todos' },
  { id: 'DIFFICULTY', label: 'Dificultad' },
  { id: 'CONTEXT', label: 'Contexto' },
  { id: 'CAMERA', label: 'Cámara' },
];

export function filterExercises(exercises: Exercise[], filter: CatalogFilterId, difficulty: Difficulty): Exercise[] {
  if (filter === 'CAMERA') return exercises.filter((exercise) => exercise.requiresCamera);
  if (filter === 'DIFFICULTY') return exercises.filter((exercise) => exercise.difficulty === difficulty);
  return exercises;
}

export function groupByCategory(exercises: Exercise[]): [string, Exercise[]][] {
  const groups = new Map<string, Exercise[]>();
  for (const exercise of exercises) {
    groups.set(exercise.categoryLabel, [...(groups.get(exercise.categoryLabel) ?? []), exercise]);
  }
  return [...groups];
}
