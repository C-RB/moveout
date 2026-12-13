import type { ExerciseValidator } from '../types.js';
import { armsUpValidator } from './armsUp.js';
import { shoulderRaisesValidator } from './shoulderRaises.js';
import { squatValidator } from './squat.js';

// El id de cada validador se asigna en validatorByExercise.ts.
export const exerciseRegistry: Record<string, ExerciseValidator> = {
  arms_up: armsUpValidator,
  shoulder_raises: shoulderRaisesValidator,
  squat: squatValidator,
};
