import { calculateAngle, distanceY } from '../geometry.js';
import {
  LEFT_ANKLE, LEFT_HIP, LEFT_KNEE, LEFT_SHOULDER, MIN_VISIBILITY,
  RIGHT_ANKLE, RIGHT_HIP, RIGHT_KNEE, RIGHT_SHOULDER,
} from '../landmarkIndices.js';
import type {
  ExerciseValidator, Landmark, ValidatorFn, ValidatorPhase, ValidatorResult, ValidatorState,
} from '../types.js';

const LEFT_SIDE = [LEFT_SHOULDER, LEFT_HIP, LEFT_KNEE, LEFT_ANKLE];
const RIGHT_SIDE = [RIGHT_SHOULDER, RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE];

// Umbrales en grados, calibrados con pruebas reales.
const STANDING_KNEE_ANGLE = 160;
const HALF_SQUAT_ANGLE = 110;
const DEEP_SQUAT_ANGLE = 90;
const MIN_HIP_ANGLE = 60;
const SHOULDER_ALIGN_TOLERANCE = 0.05;

type LevelTarget = { kneeAngle: number; successMessage: string };

const LEVEL_TARGETS: Record<number, LevelTarget> = {
  1: { kneeAngle: HALF_SQUAT_ANGLE, successMessage: '¡Buena profundidad (Nivel 1)!' },
  2: { kneeAngle: DEEP_SQUAT_ANGLE, successMessage: '¡Excelente bajada (Nivel 2)!' },
};

type VisibleSide = 'left' | 'right' | 'both' | 'none';

function getVisibleSide(landmarks: Landmark[]): VisibleSide {
  const isVisible = (index: number) => (landmarks[index]?.visibility ?? 0) >= MIN_VISIBILITY;
  const left = LEFT_SIDE.every(isVisible);
  const right = RIGHT_SIDE.every(isVisible);

  if (left && right) return 'both';
  if (left) return 'left';
  return right ? 'right' : 'none';
}

/** Ángulo del lado visible; si se ven los dos, el promedio. */
function angleOfVisibleSide(side: VisibleSide, left: number, right: number): number {
  if (side === 'both') return (left + right) / 2;
  return side === 'right' ? right : left;
}

function nextPhase(previous: ValidatorPhase, kneeAngle: number, targetReached: boolean): ValidatorPhase {
  if (kneeAngle > STANDING_KNEE_ANGLE) return 'standing';
  if (targetReached) return 'hold';
  return previous === 'hold' || previous === 'ascending' ? 'ascending' : 'descending';
}

function findFormError(side: VisibleSide, landmarks: Landmark[]): string | null {
  // Solo de frente se pueden comparar los dos hombros.
  if (side === 'both' && distanceY(landmarks[LEFT_SHOULDER], landmarks[RIGHT_SHOULDER]) > SHOULDER_ALIGN_TOLERANCE) {
    return 'Mantén los hombros alineados';
  }
  const hipAngle = angleOfVisibleSide(
    side,
    calculateAngle(landmarks[LEFT_SHOULDER], landmarks[LEFT_HIP], landmarks[LEFT_KNEE]),
    calculateAngle(landmarks[RIGHT_SHOULDER], landmarks[RIGHT_HIP], landmarks[RIGHT_KNEE]),
  );
  return hipAngle < MIN_HIP_ANGLE ? 'Mantén la espalda más recta al bajar' : null;
}

function buildValidator(level: number): ValidatorFn {
  const target = LEVEL_TARGETS[level] ?? LEVEL_TARGETS[1];

  return (landmarks: Landmark[], state: ValidatorState): ValidatorResult => {
    const side = getVisibleSide(landmarks);
    if (side === 'none') {
      return {
        ok: false,
        feedback: 'Hazte visible de perfil desde los hombros hasta los tobillos',
        repCompleted: false,
        phase: state.phase,
      };
    }

    const kneeAngle = angleOfVisibleSide(
      side,
      calculateAngle(landmarks[LEFT_HIP], landmarks[LEFT_KNEE], landmarks[LEFT_ANKLE]),
      calculateAngle(landmarks[RIGHT_HIP], landmarks[RIGHT_KNEE], landmarks[RIGHT_ANKLE]),
    );
    const targetReached = kneeAngle <= target.kneeAngle;
    const previousPhase = state.phase;
    const phase = nextPhase(previousPhase, kneeAngle, targetReached);
    state.phase = phase;

    const formError = findFormError(side, landmarks);
    if (formError) return { ok: false, feedback: formError, repCompleted: false, phase };

    const repCompleted = phase === 'standing' && (previousPhase === 'hold' || previousPhase === 'ascending');
    return { ok: true, feedback: targetReached ? target.successMessage : null, repCompleted, phase };
  };
}

export const squatValidator: ExerciseValidator = {
  id: 'squat',
  levels: { 1: buildValidator(1), 2: buildValidator(2) },
};
