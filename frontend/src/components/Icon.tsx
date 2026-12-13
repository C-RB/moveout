import { icons } from './icons.js';
import type { IconName } from './icons.js';

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return <image src={icons[name]} style={{ width: `${size}px`, height: `${size}px` }} />;
}
