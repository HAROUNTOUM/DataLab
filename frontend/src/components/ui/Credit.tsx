/** A small credit line, shown at the foot of the pages. */
export function Credit({ className = "" }: { className?: string }) {
  return <p className={`text-xs text-muted ${className}`}>Built by <span className="font-medium text-text">Toum Abdelalim</span></p>;
}
