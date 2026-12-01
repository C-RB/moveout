import { useEffect, useState } from '@lynx-js/react';

export function useCountdown(seconds: number, onFinish: () => void): number {
  const [remaining, setRemaining] = useState(seconds);

  useEffect(() => {
    if (remaining === 0) {
      onFinish();
      return;
    }
    const timer = setTimeout(() => setRemaining((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [remaining]);

  return remaining;
}
