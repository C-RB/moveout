import { MIN_VISIBILITY } from './landmarkIndices.js';
import type { Landmark } from './types.js';

export function areVisible(landmarks: Landmark[], indices: number[]): boolean {
  return indices.every((index) => (landmarks[index]?.visibility ?? 0) >= MIN_VISIBILITY);
}
