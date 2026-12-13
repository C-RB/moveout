import { exerciseRepository } from '../../api/services.js';
import type { ExerciseDetail } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
import type { AsyncState } from '../../hooks/useAsync.js';

export function useExercise(exerciseId: string): AsyncState<ExerciseDetail> {
  return useAsync(() => exerciseRepository.get(exerciseId), [exerciseId]);
}
