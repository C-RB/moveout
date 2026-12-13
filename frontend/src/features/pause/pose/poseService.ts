import type { PoseDetector } from './PoseDetector.js';
import { createMockPoseDetector } from './mockPoseDetector.js';
import { createNativePoseDetector, isNativePoseAvailable } from './nativePoseDetector.js';

export function createPoseDetector(): PoseDetector {
  return isNativePoseAvailable() ? createNativePoseDetector() : createMockPoseDetector();
}

export const hasCameraPreview = isNativePoseAvailable;
