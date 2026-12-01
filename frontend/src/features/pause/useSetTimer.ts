import { useEffect, useState } from '@lynx-js/react';

export interface SetTimer {
  remainingSeconds: number;
  isRunning: boolean;
  hasStarted: boolean;
  toggle: () => void;
}

/** Cuenta regresiva de una serie; al terminar queda detenida y lista para la siguiente. */
export function useSetTimer(durationSeconds: number, onFinish: () => void): SetTimer {
  const [elapsed, setElapsed] = useState(0);
  const [isRunning, setIsRunning] = useState(false);

  useEffect(() => {
    if (!isRunning) return;
    const timer = setTimeout(() => {
      if (elapsed + 1 < durationSeconds) {
        setElapsed(elapsed + 1);
        return;
      }
      setElapsed(0);
      setIsRunning(false);
      onFinish();
    }, 1000);
    return () => clearTimeout(timer);
  }, [isRunning, elapsed]);

  const toggle = () => setIsRunning((running) => !running);

  return { remainingSeconds: durationSeconds - elapsed, isRunning, hasStarted: elapsed > 0, toggle };
}
