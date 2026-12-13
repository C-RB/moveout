import { AppText } from './AppText.js';

export function SectionTitle({ children }: { children: string }) {
  return <AppText variant="heading">{children}</AppText>;
}
