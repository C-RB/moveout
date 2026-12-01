/**
 * La API no indica qué validador de postura usa cada ejercicio (pendiente con el equipo).
 * Los ids son los de scripts/datos-de-prueba.sql; sin validador, la pausa es manual.
 */
const VALIDATOR_BY_EXERCISE_ID: Record<string, string> = {
  '00000000-0000-4000-8000-000000000001': 'arms_up',
  '00000000-0000-4000-8000-000000000002': 'shoulder_raises',
  '00000000-0000-4000-8000-000000000003': 'squat',
};

export function validatorFor(exerciseId: string): string | undefined {
  return VALIDATOR_BY_EXERCISE_ID[exerciseId];
}
