export type Route =
  | { name: 'catalog' }
  | { name: 'exerciseConfig'; exerciseId: string }
  | { name: 'exerciseDetail'; exerciseId: string }
  | { name: 'excludedExercises' }
  | { name: 'pauseManual'; exerciseId: string }
  | { name: 'pauseCompleted' }
  | { name: 'achievements' };
