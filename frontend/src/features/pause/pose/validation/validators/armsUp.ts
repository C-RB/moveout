import { LEFT_SHOULDER, LEFT_WRIST, MIN_VISIBILITY, NOSE, RIGHT_SHOULDER, RIGHT_WRIST } from '../landmarkIndices.js';
import type { ExerciseValidator, Landmark, ValidatorResult, ValidatorState } from '../types.js';

const KEY_INDICES = [NOSE, LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_WRIST, RIGHT_WRIST];

/** Una repetición es subir las manos sobre la cabeza y bajarlas. En MediaPipe `y` crece hacia abajo. */
function validate(landmarks: Landmark[], state: ValidatorState): ValidatorResult {
  const allVisible = KEY_INDICES.every((index) => (landmarks[index]?.visibility ?? 0) >= MIN_VISIBILITY);
  if (!allVisible) {
    return { ok: false, feedback: 'Muestra tu cabeza, hombros y manos', repCompleted: false, phase: state.phase };
  }

  const nose = landmarks[NOSE];
  const handsAboveHead = landmarks[LEFT_WRIST].y < nose.y && landmarks[RIGHT_WRIST].y < nose.y;
  if (handsAboveHead) {
    state.phase = 'hold';
    return { ok: true, feedback: '¡Bien! Ahora baja las manos', repCompleted: false, phase: state.phase };
  }

  const handsDown =
    landmarks[LEFT_WRIST].y > landmarks[LEFT_SHOULDER].y &&
    landmarks[RIGHT_WRIST].y > landmarks[RIGHT_SHOULDER].y;
  const repCompleted = handsDown && state.phase === 'hold';
  if (handsDown) state.phase = 'standing';
  const feedback = repCompleted ? '¡Repetición completada!' : 'Sube las dos manos sobre la cabeza';
  return { ok: true, feedback, repCompleted, phase: state.phase };
}

export const armsUpValidator: ExerciseValidator = {
  id: 'arms_up',
  levels: { 1: validate },
};
