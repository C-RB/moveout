import { useEffect, useRef, useState } from '@lynx-js/react';

import type { Exercise } from '../../api/types.js';
import { useNavigation } from '../../navigation/Navigator.js';
import type { PoseFrame, PoseStatus } from './pose/PoseDetector.js';
import { createPoseDetector } from './pose/poseService.js';
import { validatorFor } from './pose/validatorByExercise.js';
import { useExerciseValidator } from './pose/validation/useExerciseValidator.js';
import { useRoutineProgress } from './useRoutineProgress.js';
import type { RoutineProgress } from './useRoutineProgress.js';

const NO_PERSON_TIMEOUT_MS = 10_000;
const VALIDATION_LEVEL = 1;

interface CameraRoutine {
  progress: RoutineProgress;
  feedback: string | null;
  isPaused: boolean;
  togglePause: () => void;
}

/** Une el detector de pose, el validador y el progreso, y decide cuándo cambiar de pantalla. */
export function useCameraRoutine(exerciseId: string, exercise: Exercise | null): CameraRoutine {
  const { push, replace, reset } = useNavigation();
  const [status, setStatus] = useState<PoseStatus>('DETECTING');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [isPaused, setIsPaused] = useState(false);
  const progress = useRoutineProgress(exercise, isPaused);
  const { evaluate } = useExerciseValidator(validatorFor(exerciseId), VALIDATION_LEVEL);

  // El detector se suscribe una sola vez y el ejercicio carga después: la referencia le entrega
  // siempre la versión actual del validador y del progreso.
  const handleFrame = useRef<(frame: PoseFrame) => void>(() => {});
  handleFrame.current = (frame) => {
    if (isPaused || progress.restRemaining > 0) return;
    const result = evaluate(frame);
    setFeedback(result.feedback);
    if (result.repCompleted) progress.addRep();
  };

  useEffect(() => {
    const detector = createPoseDetector();
    detector.start({
      onStatus: setStatus,
      onFrame: (frame) => handleFrame.current(frame),
    });
    return () => detector.stop();
  }, []);

  useEffect(() => {
    if (progress.isFinished) reset({ name: 'pauseCompleted' });
  }, [progress.isFinished]);

  // Con avance, en pausa o descansando no se cambia de pantalla: se perdería lo hecho.
  const hasNothingToLose = progress.currentSet === 1 && progress.reps === 0 && !isPaused;

  useEffect(() => {
    if (status === 'PERSON_FOUND') return;
    if (status === 'CAMERA_UNAVAILABLE') {
      replace({ name: 'pauseManual', exerciseId });
      return;
    }
    if (!hasNothingToLose) return;
    const timer = setTimeout(() => push({ name: 'pauseNotDetected', exerciseId }), NO_PERSON_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, [status, hasNothingToLose]);

  const togglePause = () => setIsPaused((paused) => !paused);

  return { progress, feedback, isPaused, togglePause };
}
