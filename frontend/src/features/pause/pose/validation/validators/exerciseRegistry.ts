import type { ExerciseValidator } from '../types.js';
import { armsUpValidator } from './armsUp.js';
import { shoulderRaisesValidator } from './shoulderRaises.js';
import { squatValidator } from './squat.js';

/** Para agregar un ejercicio: crear su validador y registrarlo con el `id` de `Exercise.validatorId`. */
export const exerciseRegistry: Record<string, ExerciseValidator> = {
  arms_up: armsUpValidator,
  shoulder_raises: shoulderRaisesValidator,
  squat: squatValidator,
};
