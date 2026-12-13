import type { Difficulty, Exercise } from '../../api/types.js';

export const difficultyLabel: Record<Difficulty, string> = {
  LOW: 'Dificultad baja',
  MEDIUM: 'Dificultad media',
  HIGH: 'Dificultad alta',
};

export function workLabel(exercise: Exercise): string {
  return exercise.activeSeconds === null ? `${exercise.repsPerSet} repeticiones` : `${exercise.activeSeconds} s`;
}
