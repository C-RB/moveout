import { useCallback, useEffect, useRef } from '@lynx-js/react';

import type { Landmark, ValidatorResult, ValidatorState } from './types.js';
import { exerciseRegistry } from './validators/exerciseRegistry.js';

const initialState = (): ValidatorState => ({ phase: 'standing' });

const NO_VALIDATOR_RESULT: ValidatorResult = {
  ok: true,
  feedback: null,
  repCompleted: false,
  phase: 'standing',
};

/** Evalúa cada cuadro con el validador del ejercicio; el estado no provoca renders. */
export function useExerciseValidator(validatorId: string | undefined, level: number) {
  const stateRef = useRef<ValidatorState>(initialState());
  const validate = validatorId ? exerciseRegistry[validatorId]?.levels[level] : undefined;

  useEffect(() => {
    stateRef.current = initialState();
  }, [validatorId, level]);

  const evaluate = useCallback(
    (landmarks: Landmark[]) => (validate ? validate(landmarks, stateRef.current) : NO_VALIDATOR_RESULT),
    [validate],
  );

  return { evaluate };
}
