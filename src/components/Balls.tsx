export function Ball({
  n,
  additional = false,
  size = "md",
  hit = false,
}: {
  n: number | string;
  additional?: boolean;
  size?: "sm" | "md" | "lg";
  hit?: boolean;
}) {
  return (
    <span className={`ball ball-${size} ${additional ? "is-add" : ""} ${hit ? "is-hit" : ""}`}>
      {n}
    </span>
  );
}

export function BallRow({
  numbers,
  additional,
  size = "md",
  hit,
}: {
  numbers: number[];
  additional?: number;
  size?: "sm" | "md" | "lg";
  hit?: number;
}) {
  return (
    <span className="ball-row">
      {numbers.map((n) => (
        <Ball key={n} n={n} size={size} hit={hit === n} />
      ))}
      {additional != null && <Ball n={additional} additional size={size} hit={hit === additional} />}
    </span>
  );
}

export function DigitRow({ value, tone = "turf" }: { value: string; tone?: "turf" | "gold" | "ink" }) {
  return (
    <span className="digit-row">
      {value.split("").map((digit, index) => (
        <span key={`${value}-${index}`} className={`digit tone-${tone}`}>
          {digit}
        </span>
      ))}
    </span>
  );
}
