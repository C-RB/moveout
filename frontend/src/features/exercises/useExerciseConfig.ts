import { useEffect, useState } from '@lynx-js/react';

import { exerciseRepository, preferenceRepository } from '../../api/services.js';
import type { ExercisePreference } from '../../api/types.js';
import { useAsync } from '../../hooks/useAsync.js';

async function loadConfig(exerciseId: string) {
  const [exercise, preference] = await Promise.all([
    exerciseRepository.get(exerciseId),
    preferenceRepository.get(exerciseId),
  ]);
  return { exercise, preference };
}

/** Carga la configuración, mantiene los cambios sin guardar y los envía. */
export function useExerciseConfig(exerciseId: string) {
  const state = useAsync(() => loadConfig(exerciseId), [exerciseId]);
  const [draft, setDraft] = useState<ExercisePreference | null>(null);
  const [saveFailed, setSaveFailed] = useState(false);

  useEffect(() => {
    if (state.status === 'ready') setDraft(state.data.preference);
  }, [state.status]);

  const updateDraft = (changes: Partial<ExercisePreference>) =>
    setDraft((current) => current && { ...current, ...changes });

  const saveDraft = async (): Promise<boolean> => {
    if (!draft) return false;
    try {
      await preferenceRepository.save(draft);
      return true;
    } catch {
      setSaveFailed(true);
      return false;
    }
  };

  return { state, draft, saveFailed, updateDraft, saveDraft };
}
