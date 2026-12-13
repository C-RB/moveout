import type { Exercise, ExerciseDetail, ExercisePreference, StreakSummary, Trophy } from './types.js';

export interface ExerciseRepository {
  list(): Promise<Exercise[]>;
  listExcluded(): Promise<Exercise[]>;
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
