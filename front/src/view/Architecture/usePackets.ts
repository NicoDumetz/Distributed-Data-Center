// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : usePackets.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { useCallback, useEffect, useRef, useState } from "react";

export type Point = readonly [number, number];

export interface Packet {
  id: number;
  route: Point[];
  color: string;
  start: number;
  duration: number;
  hold?: string;
}

export interface PacketPosition {
  waiting: boolean;
  id: number;
  x: number;
  y: number;
  color: string;
}

export interface SendOptions {
  delay?: number;
  duration?: number;
  hold?: string;
}

const DEFAULT_DURATION = 900;

function ease(progress: number): number {
  return progress < 0.5 ? 2 * progress * progress : 1 - (-2 * progress + 2) ** 2 / 2;
}

function pointAlong(route: Point[], progress: number): Point {
  const lengths = route.slice(1).map((point, index) => Math.hypot(point[0] - route[index][0], point[1] - route[index][1]));
  const total = lengths.reduce((sum, length) => sum + length, 0);
  let remaining = total * progress;
  for (let index = 0; index < lengths.length; index += 1) {
    if (remaining <= lengths[index] || index === lengths.length - 1) {
      const ratio = lengths[index] === 0 ? 1 : Math.min(remaining / lengths[index], 1);
      const [fromX, fromY] = route[index];
      const [toX, toY] = route[index + 1];
      return [fromX + (toX - fromX) * ratio, fromY + (toY - fromY) * ratio];
    }
    remaining -= lengths[index];
  }
  return route[route.length - 1];
}

export function usePackets() {
  const packets = useRef<Packet[]>([]);
  const highlights = useRef(new Map<string, { color: string; until: number }>());
  const frame = useRef<number | null>(null);
  const sequence = useRef(0);
  const timers = useRef(new Set<number>());
  const [now, setNow] = useState(() => performance.now());

  const tick = useCallback(() => {
    const current = performance.now();
    packets.current = packets.current.filter((packet) => packet.hold || current < packet.start + packet.duration);
    highlights.current.forEach((value, key) => {
      if (value.until < current) {
        highlights.current.delete(key);
      }
    });
    setNow(current);
    frame.current = packets.current.some((packet) => current < packet.start + packet.duration) || highlights.current.size > 0 ? requestAnimationFrame(tick) : null;
  }, []);

  const wake = useCallback(() => {
    if (frame.current === null) {
      frame.current = requestAnimationFrame(tick);
    }
  }, [tick]);

  useEffect(
    () => () => {
      if (frame.current !== null) {
        cancelAnimationFrame(frame.current);
        frame.current = null;
      }
      timers.current.forEach((timer) => window.clearTimeout(timer));
      timers.current.clear();
    },
    [],
  );

  const send = useCallback(
    (route: Point[], color: string, options: SendOptions = {}) => {
      sequence.current += 1;
      const duration = options.duration ?? DEFAULT_DURATION;
      const start = performance.now() + (options.delay ?? 0);
      packets.current.push({ id: sequence.current, route, color, start, duration, hold: options.hold });
      wake();
      return (options.delay ?? 0) + duration;
    },
    [wake],
  );

  const release = useCallback((id: string) => {
    const packet = packets.current.find((item) => item.hold === id);
    if (!packet) return 0;
    packet.hold = undefined;
    wake();
    return Math.max(0, packet.start + packet.duration - performance.now());
  }, [wake]);

  const highlight = useCallback(
    (key: string, color: string, delay = 0, length = 900) => {
      const timer = window.setTimeout(() => {
        timers.current.delete(timer);
        highlights.current.set(key, { color, until: performance.now() + length });
        wake();
      }, delay);
      timers.current.add(timer);
    },
    [wake],
  );

  const positions: PacketPosition[] = packets.current
    .filter((packet) => now >= packet.start)
    .map((packet) => {
      const [x, y] = pointAlong(packet.route, ease(Math.min((now - packet.start) / packet.duration, 1)));
      return { id: packet.id, x, y, color: packet.color, waiting: !!packet.hold && now >= packet.start + packet.duration };
    });

  const highlighted = (key: string): string | null => highlights.current.get(key)?.color ?? null;

  return { positions, send, release, highlight, highlighted };
}
