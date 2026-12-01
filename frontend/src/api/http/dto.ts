/** Forma de las respuestas de la API (snake_case) y su traducción a los modelos de la app. */
import type {
  Difficulty,
  Exercise,
  ExerciseDetail,
  ExercisePreference,
  Trophy,
  TrophyRarity,
} from '../types.js';

export interface ExerciseDto {
  id: string;
  name: string;
  category: string;
  difficulty: number;
  requires_camera: boolean;
  sets: number;
  repetitions: number | null;
  active_seconds: number | null;
  seconds_per_rep_estimate: number | null;
  rest_seconds: number;
  steps: string[];
  safety: { space_required: string; precautions: string[]; stop_if: string[] };
}

export interface EffectiveConfigurationDto {
  sets: number;
  repetitions: number | null;
  active_seconds: number | null;
  rest_seconds: number;
}

export interface ConstraintsDto {
  min_sets: number;
  max_sets: number;
  min_active_seconds: number | null;
  max_active_seconds: number | null;
  max_rest_seconds: number;
}

export interface ExerciseDetailDto {
  exercise: ExerciseDto;
  effective_configuration: EffectiveConfigurationDto;
  constraints: ConstraintsDto;
}

export interface PreferenceBodyDto {
  sets: number;
  active_seconds: number | null;
  rest_seconds: number;
  allowed_context_ids: string[];
  excluded: boolean;
}

export interface PreferenceDto extends PreferenceBodyDto {
  exercise_id: string;
  version: number;
}

const CATEGORY_LABELS: Record<string, string> = {
  ESTIRAMIENTO: 'Estiramientos',
  EJERCICIO_CORTO: 'Ejercicios cortos',
  BAJO_IMPACTO: 'Bajo impacto',
  DESCANSO_OCULAR: 'Descanso ocular',
  CAMINATA: 'Caminata',
};

function toDifficulty(level: number): Difficulty {
  if (level <= 1) return 'LOW';
  return level === 2 ? 'MEDIUM' : 'HIGH';
}

export function toExercise(dto: ExerciseDto): Exercise {
  return {
    id: dto.id,
    name: dto.name,
    categoryLabel: CATEGORY_LABELS[dto.category] ?? dto.category,
    difficulty: toDifficulty(dto.difficulty),
    requiresCamera: dto.requires_camera,
    sets: dto.sets,
    repsPerSet: dto.repetitions,
    activeSeconds: dto.active_seconds,
    secondsPerRep: dto.seconds_per_rep_estimate,
    restSeconds: dto.rest_seconds,
    steps: dto.steps,
    precautions: dto.safety.precautions,
    stopSignals: dto.safety.stop_if,
    spaceRequired: dto.safety.space_required,
  };
}

export function toExerciseDetail({ exercise, effective_configuration, constraints }: ExerciseDetailDto): ExerciseDetail {
  return {
    ...toExercise(exercise),
    sets: effective_configuration.sets,
    repsPerSet: effective_configuration.repetitions,
    activeSeconds: effective_configuration.active_seconds,
    restSeconds: effective_configuration.rest_seconds,
    limits: {
      minSets: constraints.min_sets,
      maxSets: constraints.max_sets,
      minActiveSeconds: constraints.min_active_seconds,
      maxActiveSeconds: constraints.max_active_seconds,
      maxRestSeconds: constraints.max_rest_seconds,
    },
  };
}

export function toPreferenceBody(preference: ExercisePreference): PreferenceBodyDto {
  return {
    sets: preference.sets,
    active_seconds: preference.activeSeconds,
    rest_seconds: preference.restSeconds,
    allowed_context_ids: preference.allowedContextIds,
    excluded: preference.excluded,
  };
}

export function toPreference(dto: PreferenceDto): ExercisePreference {
  return {
    exerciseId: dto.exercise_id,
    sets: dto.sets,
    activeSeconds: dto.active_seconds,
    restSeconds: dto.rest_seconds,
    allowedContextIds: dto.allowed_context_ids,
    excluded: dto.excluded,
    version: dto.version,
  };
}

export interface TrophyDto {
  id: string;
  name: string | null;
  rarity: TrophyRarity;
  secret: boolean;
  condition: string | null;
  progress: { current: number; target: number } | null;
  unlocked: boolean;
}

export function toTrophy(dto: TrophyDto): Trophy {
  const { id, name, rarity, secret, condition, progress, unlocked } = dto;
  return { id, name, rarity, secret, condition, progress, unlocked };
}
