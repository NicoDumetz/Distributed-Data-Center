// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : app.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

export const APP_NAME = "DDBS Console";
export const APP_SUBTITLE = "Distributed Data Center";

export const API_BASE_URL = import.meta.env.VITE_API_URL ?? "/api";
export const API_TIMEOUT = 30000;
export const UPLOAD_TIMEOUT = 600000;

export const SESSION_STORAGE_KEY = "ddbs-console.session";

export const PAGE_SIZE = 20;
export const MAX_PAGE_SIZE = 100;
export const MAX_PAGE_OFFSET = 10000;

export const CLUSTER_REFRESH_INTERVAL = 5000;
export const MONITORING_REFRESH_INTERVAL = 5000;
export const OPERATION_POLL_INTERVAL = 2000;

export const REGIONS = ["Beijing", "HongKong"] as const;
export const CATEGORIES = ["science", "technology"] as const;
export const GRANULARITIES = ["daily", "weekly", "monthly"] as const;
