export type Route =
  | { name: 'catalog' }
  | { name: 'exerciseConfig'; exerciseId: string }
  | { name: 'exerciseDetail'; exerciseId: string }
  | { name: 'excludedExercises' }
  | { name: 'pausePreparation'; exerciseId: string }
  | { name: 'pauseCountdown'; exerciseId: string }
  | { name: 'pauseCamera'; exerciseId: string }
  | { name: 'pauseManual'; exerciseId: string }
  | { name: 'pauseNotDetected'; exerciseId: string }
  | { name: 'pauseCompleted' }
  | { name: 'achievements'; trophyId?: string };
