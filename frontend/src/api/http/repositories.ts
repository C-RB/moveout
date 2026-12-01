import type { ExerciseRepository, PreferenceRepository } from '../repositories.js';
import type { Exercise } from '../types.js';
import { apiRequest } from './client.js';
import { applyConfiguration, toExercise, toPreference } from './dto.js';
import type { EffectiveConfigurationDto, ExerciseDto, PreferenceDto } from './dto.js';

const PAGE_SIZE = 100;

interface ExercisePageDto {
  data: ExerciseDto[];
  pagination: { next_cursor: string | null };
}

async function fetchAllPages(query: string): Promise<Exercise[]> {
  const exercises: Exercise[] = [];
  let cursor: string | null = null;
  do {
    const next: string = cursor ? `&cursor=${encodeURIComponent(cursor)}` : '';
    const page: ExercisePageDto = await apiRequest(`/exercises?limit=${PAGE_SIZE}${query}${next}`);
    exercises.push(...page.data.map(toExercise));
    cursor = page.pagination.next_cursor;
  } while (cursor);
  return exercises;
}

export const httpExerciseRepository: ExerciseRepository = {
  list: () => fetchAllPages(''),
  listExcluded: () => fetchAllPages('&excluded=true'),
  async get(id) {
    const { data } = await apiRequest<{
      data: { exercise: ExerciseDto; effective_configuration: EffectiveConfigurationDto };
    }>(`/exercises/${id}`);
    return applyConfiguration(toExercise(data.exercise), data.effective_configuration);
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
      body: {
        sets: preference.sets,
        active_seconds: preference.activeSeconds,
        rest_seconds: preference.restSeconds,
        allowed_context_ids: preference.allowedContextIds,
        excluded: preference.excluded,
      },
    });
    return toPreference(data);
  },
};
