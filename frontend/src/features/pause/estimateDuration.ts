import type { Exercise } from '../../api/types.js';

/** Misma fórmula que el backend: el descanso va solo entre series. */
export function estimateDurationSeconds(exercise: Exercise): number {
  const work = exercise.activeSeconds ?? (exercise.repsPerSet ?? 0) * (exercise.secondsPerRep ?? 0);
  return exercise.sets * work + (exercise.sets - 1) * exercise.restSeconds;
}
