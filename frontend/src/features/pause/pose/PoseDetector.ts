import type { Landmark } from './validation/types.js';

export type { Landmark };

export type PoseFrame = Landmark[];

export type PoseStatus = 'DETECTING' | 'PERSON_FOUND' | 'NO_PERSON' | 'CAMERA_UNAVAILABLE';

export interface PoseListener {
  onStatus: (status: PoseStatus) => void;
  onFrame: (frame: PoseFrame) => void;
}

export interface PoseDetector {
  start(listener: PoseListener): Promise<void>;
  stop(): void;
}
