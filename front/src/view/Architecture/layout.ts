// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : layout.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import type { Fragment } from "~/types/api";

import type { Point } from "./usePackets";

export const VIEW_WIDTH = 960;
export const VIEW_HEIGHT = 500;
export const BUS_Y = 255;
export const CONTROL_Y = 292;
export const LOWER_Y = 330;

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const CONSOLE: Box = { x: 390, y: 16, width: 180, height: 48 };
export const API: Box = { x: 360, y: 116, width: 240, height: 64 };
export const NAMENODE: Box = { x: 690, y: 116, width: 200, height: 64 };
export const DBMS3: Box = { x: 40, y: 78, width: 180, height: 110 };
export const REPLICA_COLOR = "#0284c7";
export const DATABASES: Record<Fragment, Box> = {
  dbms1: { x: 40, y: LOWER_Y, width: 180, height: 110 },
  dbms2: { x: 240, y: LOWER_Y, width: 180, height: 110 },
};

const STORAGE_LEFT = 490;
const STORAGE_RIGHT = 940;

export const FRAGMENT_COLORS: Record<Fragment, string> = {
  dbms1: "#8b5cf6",
  dbms2: "#14b8a6",
};
export const REQUEST_COLOR = "#2549ea";
export const CONTROL_COLOR = "#64748b";
export const BLOCK_COLOR = "#f59e0b";

export function centerX(box: Box): number {
  return box.x + box.width / 2;
}

export function dataNodeBoxes(count: number): Box[] {
  const slot = (STORAGE_RIGHT - STORAGE_LEFT) / Math.max(count, 1);
  const width = Math.min(150, slot - 14);
  return Array.from({ length: count }, (_, index) => ({ x: STORAGE_LEFT + slot * (index + 0.5) - width / 2, y: LOWER_Y, width, height: 110 }));
}

const apiBottom: Point = [centerX(API), API.y + API.height];
const apiBus: Point = [centerX(API), BUS_Y];

export const routes = {
  apiToReplica: [[API.x, 148], [DBMS3.x + DBMS3.width, 148]] as Point[],
  scienceCopy: [[centerX(DATABASES.dbms1), LOWER_Y], [centerX(DBMS3), DBMS3.y + DBMS3.height]] as Point[],
  consoleToApi: [[centerX(CONSOLE), CONSOLE.y + CONSOLE.height], [centerX(API), API.y]] as Point[],
  apiToConsole: [[centerX(API), API.y], [centerX(CONSOLE), CONSOLE.y + CONSOLE.height]] as Point[],
  apiToNameNode: [[API.x + API.width, API.y + API.height / 2], [NAMENODE.x, NAMENODE.y + NAMENODE.height / 2]] as Point[],
  nameNodeToApi: [[NAMENODE.x, NAMENODE.y + NAMENODE.height / 2], [API.x + API.width, API.y + API.height / 2]] as Point[],
  apiToDatabase(fragment: Fragment): Point[] {
    const target = DATABASES[fragment];
    return [apiBottom, apiBus, [centerX(target), BUS_Y], [centerX(target), target.y]];
  },
  apiToDataNode(box: Box): Point[] {
    const x = centerX(box) - 18;
    return [apiBottom, apiBus, [x, BUS_Y], [x, box.y]];
  },
  dataNodeToApi(box: Box): Point[] {
    return [...routes.apiToDataNode(box)].reverse();
  },
  nameNodeToDataNode(box: Box): Point[] {
    const x = centerX(box) + 18;
    return [[centerX(NAMENODE), NAMENODE.y + NAMENODE.height], [centerX(NAMENODE), CONTROL_Y], [x, CONTROL_Y], [x, box.y]];
  },
  dataNodeToDataNode(from: Box, to: Box): Point[] {
    const y = from.y + from.height + 14;
    return [[centerX(from), from.y + from.height], [centerX(from), y], [centerX(to), y], [centerX(to), to.y + to.height]];
  },
};
