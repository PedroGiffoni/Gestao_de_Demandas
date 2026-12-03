export function SprintfyLogo({ width, onColor = false }: { width: number; onColor?: boolean }) {
  return (
    <span
      role="img"
      aria-label="Sprintfy"
      className={onColor ? "sprintfy-logo sprintfy-logo-on-color" : "sprintfy-logo"}
      style={{ width }}
    />
  );
}
