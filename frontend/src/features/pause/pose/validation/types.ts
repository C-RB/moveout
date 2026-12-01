/** Punto del cuerpo según MediaPipe; x e y normalizados entre 0 y 1. */
export type Landmark = {
  x: number;
  y: number;
  z: number;
  visibility: number;
};

export type ValidatorPhase = 'standing' | 'descending' | 'hold' | 'ascending';

export type ValidatorResult = {
  ok: boolean;
  feedback: string | null;
  /** Verdadero solo en el cuadro que cierra una repetición. */
  repCompleted: boolean;
  phase: ValidatorPhase;
};

/** Se conserva entre cuadros. */
export type ValidatorState = {
  phase: ValidatorPhase;
};

export type ValidatorFn = (landmarks: Landmark[], state: ValidatorState) => ValidatorResult;

export type ExerciseValidator = {
  id: string;
  levels: Record<number, ValidatorFn>;
};
