import type { PoseDetector, PoseFrame, PoseListener } from './PoseDetector.js';

/** Simulador para Lynx Explorer, que no tiene el módulo nativo. */
export function createMockPoseDetector(): PoseDetector {
  let timer: ReturnType<typeof setInterval> | undefined;
  return {
    async start(listener: PoseListener) {
      listener.onStatus('DETECTING');
      setTimeout(() => listener.onStatus('PERSON_FOUND'), 800);
      timer = setInterval(() => listener.onFrame([] as PoseFrame), 100);
    },
    stop() {
      if (timer) clearInterval(timer);
    },
  };
}
