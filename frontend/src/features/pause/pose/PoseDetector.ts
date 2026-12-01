import type { Landmark } from './validation/types.js';

export type { Landmark };

/** Los 33 puntos de un cuadro, en el orden de MediaPipe. */
export type PoseFrame = Landmark[];

export type PoseStatus = 'DETECTING' | 'PERSON_FOUND' | 'NO_PERSON' | 'CAMERA_UNAVAILABLE';

export interface PoseListener {
  onStatus: (status: PoseStatus) => void;
  onFrame: (frame: PoseFrame) => void;
}

/** Frontera con MediaPipe: solo llegan puntos y estado, nunca video. */
export interface PoseDetector {
  start(listener: PoseListener): Promise<void>;
  stop(): void;
}
