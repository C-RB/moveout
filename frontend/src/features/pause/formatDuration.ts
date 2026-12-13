export function formatDuration(totalSeconds: number): string {
  if (totalSeconds < 60) return `${totalSeconds} segundos`;
  const minutes = Math.round(totalSeconds / 60);
  return minutes === 1 ? '1 minuto' : `${minutes} minutos`;
}
