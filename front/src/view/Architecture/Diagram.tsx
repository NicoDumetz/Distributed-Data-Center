// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : Diagram.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import type { ReactNode } from "react";

import { formatNumber } from "~/helpers/Format";
import { FRAGMENT_LABELS } from "~/helpers/Placement";
import type { DataNode, Dbms3Action, Dbms3Status, Fragment } from "~/types/api";

import type { Box } from "./layout";
import { API, BUS_Y, CONSOLE, CONTROL_Y, DATABASES, DBMS3, REPLICA_COLOR, FRAGMENT_COLORS, NAMENODE, VIEW_HEIGHT, VIEW_WIDTH, centerX, dataNodeBoxes, routes } from "./layout";
import { Spinner } from "./Spinner";
import type { PacketPosition, Point } from "./usePackets";

export type NodeCondition = "ok" | "warning" | "down" | "idle" | "unknown";

export interface DiagramDataNode {
  node: DataNode;
  id: string;
  condition: NodeCondition;
  label: string;
}

interface DiagramProps {
  counts: Record<Fragment, { users: number | null; articles: number | null }>;
  databaseConditions: Record<Fragment, NodeCondition>;
  nameNodeCondition: NodeCondition;
  apiCondition: NodeCondition;
  dataNodes: DiagramDataNode[] | null;
  replica?: Dbms3Status;
  replicaAction?: Dbms3Action;
  nodeStatus: "loading" | "error" | "ready";
  replication: number | null;
  underReplicated: number | null;
  positions: PacketPosition[];
  highlighted: (key: string) => string | null;
  onDataNodeClick?: (node: DiagramDataNode) => void;
}

const conditionStroke: Record<NodeCondition, string> = {
  ok: "#cbd5e1",
  warning: "#f59e0b",
  down: "#e11d48",
  idle: "#cbd5e1",
  unknown: "#cbd5e1",
};

const conditionDot: Record<NodeCondition, string> = {
  ok: "#10b981",
  warning: "#f59e0b",
  down: "#e11d48",
  idle: "#94a3b8",
  unknown: "#94a3b8",
};

function polyline(points: Point[]): string {
  return points.map(([x, y]) => `${x},${y}`).join(" ");
}

function Wire({ points, dashed = false }: { points: Point[]; dashed?: boolean }) {
  return <polyline points={polyline(points)} fill="none" stroke="#cbd5e1" strokeWidth={1.5} strokeDasharray={dashed ? "4 4" : undefined} strokeLinejoin="round" />;
}

interface NodeBoxProps {
  box: Box;
  title: string;
  subtitle: string;
  condition: NodeCondition;
  accent?: string;
  flash: string | null;
  children?: ReactNode;
  onClick?: () => void;
}

function NodeBox({ accent, box, children, condition, flash, onClick, subtitle, title }: NodeBoxProps) {
  const dimmed = condition === "idle";
  const compact = box.width < 115;
  return (
    <g onClick={onClick} className={onClick ? "cursor-pointer" : undefined} opacity={dimmed ? 0.55 : 1}>
      <rect x={box.x} y={box.y} width={box.width} height={box.height} rx={8} fill={condition === "down" ? "#fff1f2" : "#ffffff"} stroke={flash ?? conditionStroke[condition]} strokeWidth={flash || condition === "down" || condition === "warning" ? 2 : 1} style={{ transition: "stroke 200ms" }} />
      {accent ? <rect x={box.x} y={box.y + 8} width={3} height={box.height - 16} rx={1.5} fill={accent} /> : null}
      <circle cx={box.x + box.width - (compact ? 10 : 14)} cy={box.y + 15} r={4} fill={conditionDot[condition]} />
      <text x={box.x + (compact ? 9 : 14)} y={box.y + 22} fontSize={compact ? 11 : 13} fontWeight={600} fill="#0f172a">
        {title}
      </text>
      <text x={box.x + (compact ? 9 : 14)} y={box.y + 38} fontSize={compact && subtitle.length > 12 ? 9 : 11} fill="#64748b">
        {subtitle}
      </text>
      {children}
    </g>
  );
}

export function Diagram({ replica, replicaAction, apiCondition, dataNodes, nodeStatus, databaseConditions, counts, highlighted, nameNodeCondition, onDataNodeClick, positions, replication, underReplicated }: DiagramProps) {
  const boxes = dataNodeBoxes(dataNodes?.length ?? 0);
  const maxBlocks = Math.max(1, ...(dataNodes ?? []).map((item) => item.node.block_count ?? 0));
  const fragments: Fragment[] = ["dbms1", "dbms2"];
  const storageLabelX = boxes.length > 0 ? (boxes[0].x + boxes[boxes.length - 1].x + boxes[boxes.length - 1].width) / 2 : centerX(NAMENODE);

  return (
    <svg viewBox={`0 0 ${VIEW_WIDTH} ${VIEW_HEIGHT}`} className="h-auto w-full select-none" role="img" aria-label="Live architecture of the distributed data center">
      {(replica?.active || replicaAction) && (
        <g className="animate-fade-in">
          <Wire points={routes.apiToReplica} dashed />
          <Wire points={routes.scienceCopy} dashed />
          <text x={centerX(DBMS3) + 10} y={226} fontSize={11} fill={REPLICA_COLOR}>Science copy</text>
          <NodeBox box={DBMS3} title="DBMS3" subtitle={replicaAction ? { add: "Adding replica…", replicate: "Synchronizing…", check: "Verifying…", remove: "Removing…" }[replicaAction] : "MySQL · science replica"}
            condition={replicaAction || replica?.sync_failed ? "warning" : replica?.available ? "ok" : "down"}
            accent={REPLICA_COLOR} flash={highlighted("dbms3")}>
            <text x={DBMS3.x + 14} y={DBMS3.y + 68} fontSize={20} fontWeight={600} fill="#0f172a">
              {replica?.articles == null ? "–" : formatNumber(replica.articles)}
              <tspan fontSize={11} fontWeight={400} fill="#64748b">{replica?.articles === 1 ? " article" : " articles"}</tspan>
            </text>
            <text x={DBMS3.x + 14} y={DBMS3.y + 94} fontSize={20} fontWeight={600} fill="#0f172a">
              {replica?.be_read == null ? "–" : formatNumber(replica.be_read)}
              <tspan fontSize={11} fontWeight={400} fill="#64748b">{replica?.be_read === 1 ? " Be-Read row" : " Be-Read rows"}</tspan>
            </text>
          </NodeBox>
        </g>
      )}
      <Wire points={routes.consoleToApi} />
      <Wire points={routes.apiToNameNode} />
      {fragments.map((fragment) => (
        <Wire key={fragment} points={routes.apiToDatabase(fragment)} />
      ))}
      {boxes.map((box, index) => (
        <g key={index}>
          <Wire points={routes.apiToDataNode(box)} />
          <Wire points={routes.nameNodeToDataNode(box)} dashed />
        </g>
      ))}
      {boxes.length === 0 ? <Wire points={[[centerX(NAMENODE), NAMENODE.y + NAMENODE.height], [centerX(NAMENODE), CONTROL_Y]]} dashed /> : null}
      <circle cx={centerX(API)} cy={BUS_Y} r={3} fill="#94a3b8" />

      <NodeBox box={CONSOLE} title="Web console" subtitle="React · this browser" condition="ok" flash={highlighted("console")} />
      <NodeBox box={API} title="FastAPI backend" subtitle="JWT auth · region / category router" condition={apiCondition} flash={highlighted("api")} />
      <NodeBox box={NAMENODE} title="HDFS NameNode" subtitle="Namespace · block placement" condition={nameNodeCondition} flash={highlighted("namenode")} />

      {fragments.map((fragment) => {
        const box = DATABASES[fragment];
        const count = counts[fragment];
        return (
          <NodeBox key={fragment} box={box} title={FRAGMENT_LABELS[fragment]} subtitle={fragment === "dbms1" ? "MySQL · Beijing · science" : "MySQL · Hong Kong · all articles"} condition={databaseConditions[fragment]} accent={FRAGMENT_COLORS[fragment]} flash={highlighted(fragment)}>
            <text x={box.x + 14} y={box.y + 68} fontSize={20} fontWeight={600} fill="#0f172a" className="tabular-nums">
              {count.users === null ? "–" : formatNumber(count.users)}
              <tspan fontSize={11} fontWeight={400} fill="#64748b">
                {" "}
                users
              </tspan>
            </text>
            <text x={box.x + 14} y={box.y + 94} fontSize={20} fontWeight={600} fill="#0f172a" className="tabular-nums">
              {count.articles === null ? "–" : formatNumber(count.articles)}
              <tspan fontSize={11} fontWeight={400} fill="#64748b">
                {" "}
                articles
              </tspan>
            </text>
          </NodeBox>
        );
      })}

      {(dataNodes ?? []).map((item, index) => {
        const box = boxes[index];
        const blocks = item.node.block_count;
        const barWidth = box.width - 28;
        return (
          <NodeBox key={item.id} box={box} title={item.id} subtitle={item.label} condition={item.condition} flash={highlighted(`datanode:${item.id}`)} onClick={onDataNodeClick ? () => onDataNodeClick(item) : undefined}>
            <text x={box.x + 14} y={box.y + 72} fontSize={22} fontWeight={600} fill="#0f172a" className="tabular-nums">
              {blocks === null ? "–" : formatNumber(blocks)}
            </text>
            <text x={box.x + 14} y={box.y + 88} fontSize={11} fill="#64748b">
              block replicas
            </text>
            <rect x={box.x + 14} y={box.y + 95} width={barWidth} height={5} rx={2.5} fill="#f1f5f9" />
            <rect x={box.x + 14} y={box.y + 95} width={barWidth * Math.min((blocks ?? 0) / maxBlocks, 1)} height={5} rx={2.5} fill={item.condition === "down" ? "#e11d48" : "#f59e0b"} style={{ transition: "width 600ms ease" }} />
          </NodeBox>
        );
      })}

      {dataNodes?.length === 0 && (
        <g role="status">
          {nodeStatus === "loading" && <Spinner point={[715, 366]} color="#2549ea" />}
          <text x={715} y={397} fontSize={14} fill={nodeStatus === "error" ? "#be123c" : "#64748b"} textAnchor="middle">
            {nodeStatus === "loading" ? "Loading DataNodes…" : nodeStatus === "error" ? "DataNodes unavailable" : "No DataNodes registered"}
          </text>
        </g>
      )}
      {dataNodes === null ? (
        <text x={centerX(NAMENODE)} y={CONTROL_Y + 60} fontSize={12} fill="#94a3b8" textAnchor="middle">
          DataNode details are visible to administrators
        </text>
      ) : null}

      <text x={(DATABASES.dbms1.x + DATABASES.dbms2.x + DATABASES.dbms2.width) / 2} y={VIEW_HEIGHT - 12} fontSize={11} fill="#64748b" textAnchor="middle" letterSpacing={0.6}>
        METADATA · FRAGMENTS + SCIENCE REPLICA
      </text>
      <text x={storageLabelX} y={VIEW_HEIGHT - 12} fontSize={11} fill="#64748b" textAnchor="middle" letterSpacing={0.6}>
        {`ARTICLE FILES · HDFS${replication ? ` · REPLICATION ×${replication}` : ""}`}
        {underReplicated ? <tspan fill="#d97706">{` · ${formatNumber(underReplicated)} UNDER-REPLICATED`}</tspan> : null}
      </text>

      {positions.map((packet) => packet.waiting ? (
        <Spinner key={packet.id} point={[packet.x, packet.y]} color={packet.color} />
      ) : (
        <circle key={packet.id} cx={packet.x} cy={packet.y} r={5} fill={packet.color} stroke="#ffffff" strokeWidth={1.5} />
      ))}
    </svg>
  );
}
