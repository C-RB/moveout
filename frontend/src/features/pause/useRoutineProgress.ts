import { useEffect, useState } from '@lynx-js/react';

import type { Exercise } from '../../api/types.js';

const DEFAULT_REPS_PER_SET = 10;

export interface RoutineProgress {
  currentSet: number;
  reps: number;
  repsPerSet: number;
  /** Segundos que faltan del descanso entre series; 0 si no se está descansando. */
  restRemaining: number;
  isFinished: boolean;
  addRep: () => void;
  /** Cierra la serie actual: la usan los ejercicios por tiempo. */
  completeSet: () => void;
  skipRest: () => void;
}

/** Avanza repeticiones, series y descansos; en pausa no cuenta ni corre el descanso. */
export function useRoutineProgress(exercise: Exercise | null, isPaused = false): RoutineProgress {
  const totalSets = exercise?.sets ?? 1;
  const repsPerSet = exercise?.repsPerSet ?? DEFAULT_REPS_PER_SET;
  const [currentSet, setCurrentSet] = useState(1);
  const [reps, setReps] = useState(0);
  const [restRemaining, setRestRemaining] = useState(0);
  const [isFinished, setIsFinished] = useState(false);

  useEffect(() => {
    if (isPaused || restRemaining === 0) return;
    const timer = setTimeout(() => setRestRemaining((seconds) => seconds - 1), 1000);
    return () => clearTimeout(timer);
  }, [restRemaining, isPaused]);

  const completeSet = () => {
    if (currentSet < totalSets) {
      setCurrentSet(currentSet + 1);
      setReps(0);
      setRestRemaining(exercise?.restSeconds ?? 0);
    } else {
      setReps(repsPerSet);
      setIsFinished(true);
    }
  };

  const addRep = () => {
    if (isPaused || isFinished || restRemaining > 0) return;
    if (reps + 1 < repsPerSet) setReps(reps + 1);
    else completeSet();
  };

  const skipRest = () => setRestRemaining(0);

  return { currentSet, reps, repsPerSet, restRemaining, isFinished, addRep, completeSet, skipRest };
}
