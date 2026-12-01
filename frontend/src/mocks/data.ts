import type { Exercise, StreakSummary, Trophy } from '../api/types.js';

const STOP_SIGNALS = ['Dolor', 'Mareo', 'Pérdida de equilibrio', 'Malestar'];

// Mismos ids que scripts/datos-de-prueba.sql, para que los validadores de postura coincidan.
export const exercises: Exercise[] = [
  {
    id: '00000000-0000-4000-8000-000000000001',
    name: 'Brazos arriba',
    categoryLabel: 'Estiramientos',
    difficulty: 'LOW',
    requiresCamera: true,
    sets: 2,
    repsPerSet: 5,
    activeSeconds: null,
    secondsPerRep: 4,
    restSeconds: 15,
    steps: ['Ponte de frente a la cámara.', 'Sube las dos manos sobre la cabeza.', 'Bájalas a los costados.'],
    precautions: ['Muévete sin brusquedad.'],
    stopSignals: STOP_SIGNALS,
    spaceRequired: 'Espacio para levantar los brazos',
  },
  {
    id: '00000000-0000-4000-8000-000000000002',
    name: 'Elevación lateral de brazos',
    categoryLabel: 'Estiramientos',
    difficulty: 'LOW',
    requiresCamera: true,
    sets: 2,
    repsPerSet: 5,
    activeSeconds: null,
    secondsPerRep: 4,
    restSeconds: 15,
    steps: ['Ponte de frente, brazos a los costados.', 'Súbelos estirados hasta los hombros.', 'Bájalos lentamente.'],
    precautions: ['No subas por sobre los hombros si molesta.'],
    stopSignals: STOP_SIGNALS,
    spaceRequired: 'Espacio para abrir los brazos',
  },
  {
    id: '00000000-0000-4000-8000-000000000003',
    name: 'Sentadillas Clásicas',
    categoryLabel: 'Ejercicios cortos',
    difficulty: 'MEDIUM',
    requiresCamera: true,
    sets: 3,
    repsPerSet: 10,
    activeSeconds: null,
    secondsPerRep: 3,
    restSeconds: 30,
    steps: ['Separa los pies a la anchura de tus hombros.', 'Flexiona rodillas y cadera.', 'Sube empujando con los talones.'],
    precautions: ['Mantén la espalda recta y las rodillas sin irse hacia adentro.'],
    stopSignals: STOP_SIGNALS,
    spaceRequired: 'Dos metros libres',
  },
];

export const streak: StreakSummary = {
  days: 12,
  forgivenessAvailable: true,
  week: [true, true, true, false, true, false, false],
};

export const trophies: Trophy[] = [
  {
    id: 'legendary-streak',
    name: 'Racha Legendaria',
    rarity: 'EPICO',
    secret: false,
    condition: 'Mantén tus hábitos durante 30 días.',
    progress: { current: 15, target: 30 },
    unlocked: false,
  },
  {
    id: 'quiet-night',
    name: 'Noche tranquila',
    rarity: 'RARO',
    secret: false,
    condition: 'Pasa una noche sin superar tu límite.',
    progress: { current: 1, target: 1 },
    unlocked: true,
  },
  {
    id: 'first-step',
    name: 'Primer paso',
    rarity: 'COMUN',
    secret: false,
    condition: 'Completa tu primera pausa.',
    progress: { current: 1, target: 1 },
    unlocked: true,
  },
  { id: 'hidden', name: null, rarity: 'SECRETO', secret: true, condition: null, progress: null, unlocked: false },
];
