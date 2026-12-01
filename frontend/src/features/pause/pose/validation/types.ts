// x e y van de 0 a 1.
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
  // Solo en el cuadro que cierra la repetición.
  repCompleted: boolean;
  phase: ValidatorPhase;
};

export type ValidatorState = {
  phase: ValidatorPhase;
};

export type ValidatorFn = (landmarks: Landmark[], state: ValidatorState) => ValidatorResult;

export type ExerciseValidator = {
  id: string;
  levels: Record<number, ValidatorFn>;
};
