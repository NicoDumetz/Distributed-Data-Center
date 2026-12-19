import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";

import { Monitoring } from "~/api";
import { queryKeys } from "~/constants/queryKeys";
import type { ActivityEvent } from "~/helpers/Activity";
import type { Dbms3Action } from "~/types/api";

import { FRAGMENT_COLORS, REPLICA_COLOR, REQUEST_COLOR, routes } from "./layout";
import type { usePackets } from "./usePackets";

const replicaKey = ["architecture", "dbms3"] as const;
type ReplicaEvent = Extract<ActivityEvent, { kind: "dbms3" }>;

export function useReplica(isAdmin: boolean, { send, release, highlight }: ReturnType<typeof usePackets>) {
  const client = useQueryClient();
  const status = useQuery({ queryKey: replicaKey, queryFn: Monitoring.dbms3, enabled: isAdmin, refetchInterval: 5000 });
  const [action, setAction] = useState<Dbms3Action>();
  const current = useRef<string | null>(null);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const animateReplica = useCallback((event: ReplicaEvent) => {
    if (!isAdmin) return;
    const { requestId, phase, action } = event;
    const copying = action === "add" || action === "replicate";
    if (phase === "start") {
      if (current.current) return;
      current.current = requestId;
      setAction(action);
      send(routes.consoleToApi, REQUEST_COLOR, { duration: 300 });
      highlight("api", REQUEST_COLOR, 300, 500);
      if (copying) {
        send(routes.apiToDatabase("dbms1"), FRAGMENT_COLORS.dbms1, { delay: 300, duration: 450 });
        highlight("dbms1", REPLICA_COLOR, 750);
        for (let i = 0; i < 3; i++) {
          send(routes.scienceCopy, REPLICA_COLOR, { delay: 750 + 120 * i, duration: 550, hold: i === 2 ? requestId : undefined });
        }
      } else {
        send(routes.apiToReplica, REPLICA_COLOR, { delay: 300, duration: 450, hold: requestId });
        highlight("dbms1", REPLICA_COLOR, 500);
      }
      return;
    }

    void client.invalidateQueries({ queryKey: replicaKey });
    void client.invalidateQueries({ queryKey: queryKeys.databases });
    if (current.current !== requestId) return;
    const delay = release(requestId);
    const color = phase === "done" ? "#059669" : "#e11d48";
    highlight("dbms3", color, delay, 650);
    send([...routes.apiToReplica].reverse(), color, { delay, duration: 350 });
    send(routes.apiToConsole, color, { delay: delay + 350, duration: 300 });
    timer.current = window.setTimeout(() => {
      current.current = null;
      setAction(undefined);
    }, delay + 650);
  }, [client, highlight, isAdmin, release, send]);

  const showWrite = useCallback((delay: number) => {
    if (!isAdmin || current.current) return;
    const cached = client.getQueryData<Awaited<ReturnType<typeof Monitoring.dbms3>>>(replicaKey);
    if (!cached?.active) return;
    const start = performance.now();
    void client.fetchQuery({ queryKey: replicaKey, queryFn: Monitoring.dbms3, staleTime: 0 }).then((snapshot) => {
      if (!snapshot.active || !snapshot.available || snapshot.sync_failed) return;
      const wait = Math.max(0, delay - (performance.now() - start));
      send(routes.scienceCopy, REPLICA_COLOR, { delay: wait, duration: 650 });
      highlight("dbms3", REPLICA_COLOR, wait + 650);
    }).catch(() => undefined);
  }, [client, highlight, isAdmin, send]);

  return { action, status, animateReplica, showWrite };
}
