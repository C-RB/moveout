import {
  mockAchievementRepository,
  mockExerciseRepository,
  mockPreferenceRepository,
} from '../mocks/repositories.js';

/** Único lugar donde se elige la implementación de datos. */
export const exerciseRepository = mockExerciseRepository;
export const preferenceRepository = mockPreferenceRepository;
export const achievementRepository = mockAchievementRepository;
