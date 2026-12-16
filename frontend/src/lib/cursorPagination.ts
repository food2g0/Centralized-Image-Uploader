import { useEffect, useState } from "react";

// Cursor-based pagination state: a stack of cursors seen so far, so "Prev"
// can pop back without re-querying from page 1. resetKey must be a stable
// primitive (e.g. a template string of the active filters) - passing a
// fresh array/object literal each render would reset on every render.
export function useCursorPagination(resetKey: string | number) {
  const [stack, setStack] = useState<(string | undefined)[]>([undefined]);

  useEffect(() => {
    setStack([undefined]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resetKey]);

  const cursor = stack[stack.length - 1];
  const pageNumber = stack.length;
  const canPrev = stack.length > 1;

  function next(nextCursor: string | null | undefined) {
    if (!nextCursor) return;
    setStack((s) => [...s, nextCursor]);
  }

  function prev() {
    setStack((s) => (s.length > 1 ? s.slice(0, -1) : s));
  }

  return { cursor, pageNumber, canPrev, next, prev };
}
