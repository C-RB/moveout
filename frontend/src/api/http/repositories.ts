import type { ExerciseRepository, PreferenceRepository, TrophyRepository } from '../repositories.js';
import type { Exercise } from '../types.js';
import { apiRequest, fetchAllPages } from './client.js';
import { toExercise, toExerciseDetail, toPreference, toPreferenceBody, toTrophy } from './dto.js';
import type { ExerciseDetailDto, ExerciseDto, PreferenceDto, TrophyDto } from './dto.js';

async function listExercises(filter = ''): Promise<Exercise[]> {
  const exercises = await fetchAllPages<ExerciseDto>(`/exercises${filter}`);
  return exercises.map(toExercise);
}

export const httpExerciseRepository: ExerciseRepository = {
  list: () => listExercises(),
  listExcluded: () => listExercises('?excluded=true'),
  async get(id) {
    const { data } = await apiRequest<{ data: ExerciseDetailDto }>(`/exercises/${id}`);
    return toExerciseDetail(data);
  },
};

export const httpPreferenceRepository: PreferenceRepository = {
  async get(exerciseId) {
    const { data } = await apiRequest<{ data: PreferenceDto }>(`/me/exercise-preferences/${exerciseId}`);
    return toPreference(data);
  },
  async save(preference) {
    const { data } = await apiRequest<{ data: PreferenceDto }>(`/me/exercise-preferences/${preference.exerciseId}`, {
      method: 'PUT',
      headers: { 'If-Match': `"${preference.version}"` },
      body: toPreferenceBody(preference),
    });
    return toPreference(data);
  },
};

export const httpTrophyRepository: TrophyRepository = {
  async list() {
    const trophies = await fetchAllPages<TrophyDto>('/gamification/trophies');
    return trophies.map(toTrophy);
  },
};
