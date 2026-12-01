type Point3D = { x: number; y: number; z: number };

/** Ángulo en grados en el vértice `b`, entre los segmentos b→a y b→c. */
export function calculateAngle(a: Point3D, b: Point3D, c: Point3D): number {
  const toA = { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z };
  const toC = { x: c.x - b.x, y: c.y - b.y, z: c.z - b.z };
  const lengths = Math.hypot(toA.x, toA.y, toA.z) * Math.hypot(toC.x, toC.y, toC.z);
  if (lengths === 0) return 0;

  const dot = toA.x * toC.x + toA.y * toC.y + toA.z * toC.z;
  // El redondeo puede dejar el coseno apenas fuera de [-1, 1] y acos daría NaN.
  const cosine = Math.max(-1, Math.min(1, dot / lengths));
  return (Math.acos(cosine) * 180) / Math.PI;
}

export function distanceY(a: { y: number }, b: { y: number }): number {
  return Math.abs(a.y - b.y);
}
