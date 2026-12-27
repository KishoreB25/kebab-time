"use client";

import { useCallback, useEffect, useState } from "react";
import type { MouseEvent } from "react";

/**
 * Subtle GPU-composited 3D perspective hover tilt (max ~4 deg).
 * Automatically disabled on touch devices and prefers-reduced-motion.
 */
export function useTilt3D(maxDegrees = 4) {
  const [enabled, setEnabled] = useState(false);
  const [transform, setTransform] = useState("perspective(900px) rotateX(0deg) rotateY(0deg)");

  useEffect(() => {
    if (typeof window === "undefined") return;
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setEnabled(finePointer && !reduced);
  }, []);

  const onMouseMove = useCallback(
    (e: MouseEvent<HTMLElement>) => {
      if (!enabled) return;
      const rect = e.currentTarget.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width - 0.5;
      const py = (e.clientY - rect.top) / rect.height - 0.5;
      const rx = (-py * maxDegrees * 2).toFixed(2);
      const ry = (px * maxDegrees * 2).toFixed(2);
      setTransform(`perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg) translateZ(2px)`);
    },
    [enabled, maxDegrees]
  );

  const onMouseLeave = useCallback(() => {
    setTransform("perspective(900px) rotateX(0deg) rotateY(0deg)");
  }, []);

  return {
    style: enabled ? { transform } : undefined,
    onMouseMove,
    onMouseLeave,
  };
}
