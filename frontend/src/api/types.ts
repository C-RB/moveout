export type Difficulty = 'LOW' | 'MEDIUM' | 'HIGH';

export interface Exercise {
  id: string;
  name: string;
  categoryLabel: string;
  difficulty: Difficulty;
  requiresCamera: boolean;
  sets: number;
  /** Null en los ejercicios por tiempo. */
  repsPerSet: number | null;
  /** Null en los ejercicios por repeticiones. */
  activeSeconds: number | null;
  secondsPerRep: number | null;
  restSeconds: number;
  steps: string[];
  precautions: string[];
  stopSignals: string[];
  spaceRequired: string;
}

/** Rangos que la API admite al personalizar un ejercicio. */
export interface ExerciseLimits {
  minSets: number;
  maxSets: number;
  /** Null en los ejercicios por repeticiones. */
  minActiveSeconds: number | null;
  maxActiveSeconds: number | null;
  maxRestSeconds: number;
}

export type ExerciseDetail = Exercise & { limits: ExerciseLimits };

export interface ExercisePreference {
  exerciseId: string;
  sets: number;
  activeSeconds: number | null;
  restSeconds: number;
  allowedContextIds: string[];
  excluded: boolean;
  /** Control de concurrencia: 0 mientras no se ha guardado. */
  version: number;
}

export type TrophyRarity = 'COMUN' | 'RARO' | 'EPICO' | 'SECRETO';

export interface Trophy {
  id: string;
  /** Null mientras un trofeo secreto siga bloqueado, igual que la condición y el avance. */
  name: string | null;
  rarity: TrophyRarity;
  secret: boolean;
  condition: string | null;
  progress: { current: number; target: number } | null;
  unlocked: boolean;
}

export interface StreakSummary {
  days: number;
  forgivenessAvailable: boolean;
  /** Lunes a domingo: true si hubo pausa ese día. */
  week: boolean[];
}
