import { exerciseRepository } from '../../api/services.js';
import type { Exercise } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';
import type { AsyncState } from '../../hooks/useAsync.js';

export function useExercise(exerciseId: string): AsyncState<Exercise> {
  return useAsync(() => exerciseRepository.get(exerciseId), [exerciseId]);
}
