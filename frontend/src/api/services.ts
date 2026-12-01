import {
  mockAchievementRepository,
  mockExerciseRepository,
  mockPreferenceRepository,
} from '../mocks/repositories.js';
import { isApiConfigured } from './http/config.js';
import { httpExerciseRepository, httpPreferenceRepository } from './http/repositories.js';

/** Único lugar donde se elige la implementación de datos. */
export const exerciseRepository = isApiConfigured ? httpExerciseRepository : mockExerciseRepository;
export const preferenceRepository = isApiConfigured ? httpPreferenceRepository : mockPreferenceRepository;
// La API aún no entrega trofeos ni rachas.
export const achievementRepository = mockAchievementRepository;
