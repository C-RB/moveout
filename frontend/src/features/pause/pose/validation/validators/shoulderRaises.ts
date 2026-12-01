import { calculateAngle } from '../geometry.js';
import {
  LEFT_ELBOW, LEFT_HIP, LEFT_SHOULDER, LEFT_WRIST, MIN_VISIBILITY,
  RIGHT_ELBOW, RIGHT_HIP, RIGHT_SHOULDER, RIGHT_WRIST,
} from '../landmarkIndices.js';
import type {
  ExerciseValidator, Landmark, ValidatorPhase, ValidatorResult, ValidatorState,
} from '../types.js';

const KEY_INDICES = [
  LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_ELBOW, RIGHT_ELBOW,
  LEFT_WRIST, RIGHT_WRIST, LEFT_HIP, RIGHT_HIP,
];

// Ángulos en grados (cadera-hombro-codo para la altura del brazo).
const RESTING_ARM_ANGLE = 50;
const RAISED_ARM_ANGLE = 85;
const STRAIGHT_ELBOW_ANGLE = 150;
const ARM_SYMMETRY_TOLERANCE = 25;

function nextPhase(previous: ValidatorPhase, armAngle: number): ValidatorPhase {
  if (armAngle < RESTING_ARM_ANGLE) return 'standing';
  if (armAngle >= RAISED_ARM_ANGLE) return 'hold';
  return previous === 'hold' || previous === 'ascending' ? 'ascending' : 'descending';
}

function findFormError(landmarks: Landmark[], leftArm: number, rightArm: number): string | null {
  const leftElbow = calculateAngle(landmarks[LEFT_SHOULDER], landmarks[LEFT_ELBOW], landmarks[LEFT_WRIST]);
  const rightElbow = calculateAngle(landmarks[RIGHT_SHOULDER], landmarks[RIGHT_ELBOW], landmarks[RIGHT_WRIST]);
  if (leftElbow <= STRAIGHT_ELBOW_ANGLE || rightElbow <= STRAIGHT_ELBOW_ANGLE) return 'Estira los codos';
  if (Math.abs(leftArm - rightArm) > ARM_SYMMETRY_TOLERANCE) return 'Sube los dos brazos a la misma altura';
  return null;
}

const PHASE_MESSAGES: Record<ValidatorPhase, string> = {
  standing: 'Levanta tus brazos',
  descending: '¡Bien! Sigue subiendo',
  hold: '¡Mantén la posición!',
  ascending: 'Baja los brazos lentamente',
};

function validate(landmarks: Landmark[], state: ValidatorState): ValidatorResult {
  const allVisible = KEY_INDICES.every((index) => (landmarks[index]?.visibility ?? 0) >= MIN_VISIBILITY);
  if (!allVisible) {
    return { ok: false, feedback: 'Aléjate: deben verse tus manos y tu cintura', repCompleted: false, phase: state.phase };
  }

  const leftArm = calculateAngle(landmarks[LEFT_HIP], landmarks[LEFT_SHOULDER], landmarks[LEFT_ELBOW]);
  const rightArm = calculateAngle(landmarks[RIGHT_HIP], landmarks[RIGHT_SHOULDER], landmarks[RIGHT_ELBOW]);
  const previousPhase = state.phase;
  const phase = nextPhase(previousPhase, (leftArm + rightArm) / 2);
  state.phase = phase;

  // En reposo no se revisa la forma: los codos relajados darían falsos errores.
  const formError = phase === 'standing' ? null : findFormError(landmarks, leftArm, rightArm);
  if (formError) return { ok: false, feedback: formError, repCompleted: false, phase };

  const repCompleted = phase === 'standing' && (previousPhase === 'hold' || previousPhase === 'ascending');
  const feedback = repCompleted ? '¡Repetición completada!' : PHASE_MESSAGES[phase];
  return { ok: true, feedback, repCompleted, phase };
}

export const shoulderRaisesValidator: ExerciseValidator = {
  id: 'shoulder_raises',
  levels: { 1: validate },
};
