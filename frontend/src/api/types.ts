export type Difficulty = 'LOW' | 'MEDIUM' | 'HIGH';

export interface Exercise {
  id: string;
  name: string;
  categoryLabel: string;
  difficulty: Difficulty;
  requiresCamera: boolean;
  sets: number;
  // Null si es por tiempo.
  repsPerSet: number | null;
  // Null si es por repeticiones.
  activeSeconds: number | null;
  secondsPerRep: number | null;
  restSeconds: number;
  steps: string[];
  precautions: string[];
  stopSignals: string[];
  spaceRequired: string;
}

export interface ExerciseLimits {
  minSets: number;
  maxSets: number;
  // Null si es por repeticiones.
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
  // 0 si nunca se ha guardado.
  version: number;
}

export type TrophyRarity = 'COMUN' | 'RARO' | 'EPICO' | 'SECRETO';

export interface Trophy {
  id: string;
  // Los secretos bloqueados llegan sin nombre, condición ni avance.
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
  // De lunes a domingo.
  week: boolean[];
}
