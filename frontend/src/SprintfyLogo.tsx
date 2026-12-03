export function SprintfyLogo({ width, onColor = false }: { width: number; onColor?: boolean }) {
  return (
    <span className={onColor ? "sprintfy-logo sprintfy-logo-on-color" : "sprintfy-logo"}>
      <img
        src="/marca/sprintfy.jpg"
        alt="Sprintfy"
        width={width}
        height={Math.round(width * 426 / 1280)}
      />
    </span>
  );
}
