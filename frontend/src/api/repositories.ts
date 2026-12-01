import type { Exercise, ExerciseDetail, ExercisePreference, StreakSummary, Trophy } from './types.js';

/** Las vistas dependen de estas interfaces, no de una implementación concreta. */
export interface ExerciseRepository {
  /** Ejercicios que se le pueden sugerir. */
  list(): Promise<Exercise[]>;
  listExcluded(): Promise<Exercise[]>;
  /** Incluye la configuración personal ya aplicada. */
  get(id: string): Promise<ExerciseDetail>;
}

export interface PreferenceRepository {
  get(exerciseId: string): Promise<ExercisePreference>;
  save(preference: ExercisePreference): Promise<ExercisePreference>;
}

export interface StreakRepository {
  get(): Promise<StreakSummary>;
}

export interface TrophyRepository {
  list(): Promise<Trophy[]>;
}
