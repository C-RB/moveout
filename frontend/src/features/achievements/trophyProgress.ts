import type { Trophy, TrophyRarity } from '../../api/types.js';

const RARITY_ORDER: Record<TrophyRarity, number> = { COMUN: 0, RARO: 1, EPICO: 2, SECRETO: 3 };

export function progressRatio(trophy: Trophy): number {
  return trophy.progress ? trophy.progress.current / trophy.progress.target : 0;
}

// Primero el más avanzado; sin avance, el más común.
function byCloseness(first: Trophy, second: Trophy): number {
  return progressRatio(second) - progressRatio(first) || RARITY_ORDER[first.rarity] - RARITY_ORDER[second.rarity];
}

export function findNextTrophy(trophies: Trophy[]): Trophy | undefined {
  return trophies.filter((trophy) => !trophy.unlocked && !trophy.secret).sort(byCloseness)[0];
}
