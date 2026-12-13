import type { Trophy } from '../../api/types.js';
import type { IconName } from '../../components/icons.js';

export function emblemIcon(trophy: Trophy): IconName {
  return trophy.rarity === 'RARO' ? 'moon' : 'trophy';
}
