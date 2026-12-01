import type {
  ExerciseRepository,
  PreferenceRepository,
  StreakRepository,
  TrophyRepository,
} from '../api/repositories.js';
import type { Exercise, ExercisePreference } from '../api/types.js';
import { exercises, streak, trophies } from './data.js';

const preferences = new Map<string, ExercisePreference>();

function preferenceOf(exercise: Exercise): ExercisePreference {
  return (
    preferences.get(exercise.id) ?? {
      exerciseId: exercise.id,
      sets: exercise.sets,
      activeSeconds: exercise.activeSeconds,
      restSeconds: exercise.restSeconds,
      allowedContextIds: [],
      excluded: false,
      version: 0,
    }
  );
}

function findExercise(id: string): Exercise {
  const exercise = exercises.find((item) => item.id === id);
  if (!exercise) throw new Error(`Ejercicio no encontrado: ${id}`);
  return exercise;
}

export const mockExerciseRepository: ExerciseRepository = {
  list: async () => exercises.filter((exercise) => !preferenceOf(exercise).excluded),
  listExcluded: async () => exercises.filter((exercise) => preferenceOf(exercise).excluded),
  get: async (id) => {
    const exercise = findExercise(id);
    const { sets, activeSeconds, restSeconds } = preferenceOf(exercise);
    return { ...exercise, sets, activeSeconds, restSeconds };
  },
};

export const mockPreferenceRepository: PreferenceRepository = {
  get: async (exerciseId) => preferenceOf(findExercise(exerciseId)),
  save: async (preference) => {
    const saved = { ...preference, version: preference.version + 1 };
    preferences.set(preference.exerciseId, saved);
    return saved;
  },
};

export const mockStreakRepository: StreakRepository = {
  get: async () => streak,
};

export const mockTrophyRepository: TrophyRepository = {
  list: async () => trophies,
};
