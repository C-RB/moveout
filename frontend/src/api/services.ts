import {
  mockExerciseRepository,
  mockPreferenceRepository,
  mockStreakRepository,
  mockTrophyRepository,
} from '../mocks/repositories.js';
import { isApiConfigured } from './http/config.js';
import { httpExerciseRepository, httpPreferenceRepository, httpTrophyRepository } from './http/repositories.js';

/** Único lugar donde se elige la implementación de datos. */
export const exerciseRepository = isApiConfigured ? httpExerciseRepository : mockExerciseRepository;
export const preferenceRepository = isApiConfigured ? httpPreferenceRepository : mockPreferenceRepository;
export const trophyRepository = isApiConfigured ? httpTrophyRepository : mockTrophyRepository;
// La API aún no entrega rachas.
export const streakRepository = mockStreakRepository;
