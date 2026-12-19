// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.ts
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

export type UserRole = "ADMIN" | "RADIOLOGIST";

export type Fragment = "dbms1" | "dbms2";

export type Region = "Beijing" | "HongKong";

export type Category = "science" | "technology";

export type Granularity = "daily" | "weekly" | "monthly";

export type ContentType = "text" | "image" | "video";

export interface Page<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface PageQuery {
  offset?: number;
  limit?: number;
}

export interface ApiErrorBody {
  detail?: string | Array<{ loc?: Array<string | number>; msg?: string }>;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface Account {
  username: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AccountCreate {
  username: string;
  password: string;
  role: UserRole;
}

export interface AccountUpdate {
  password?: string;
  role?: UserRole;
  is_active?: boolean;
}

export interface CourseUserInput {
  /** Omit on create: the API assigns the next numeric uid. */
  uid?: string;
  name: string;
  gender?: string | null;
  email?: string | null;
  phone?: string | null;
  dept?: string | null;
  grade?: string | null;
  language?: string | null;
  region: Region;
  role?: string | null;
  preferTags?: string | null;
  obtainedCredits?: number | null;
}

export interface CourseUser extends CourseUserInput {
  id: string;
  uid: string;
  timestamp: string;
}

export interface CourseUserQuery extends PageQuery {
  region?: Region;
  name?: string;
}

export interface ArticleInput {
  aid?: string;
  title: string;
  category: Category;
  abstract?: string | null;
  articleTags?: string | null;
  authors?: string | null;
  language?: string | null;
  text?: string | null;
  image?: string[] | null;
  video?: string | null;
}

export interface Article extends ArticleInput {
  aid: string;
  id: string;
  timestamp: string;
}

export interface ArticleQuery extends PageQuery {
  category?: Category;
  title?: string;
  language?: string;
}

export interface ContentUploadResponse {
  aid: string;
  filename: string;
  content_type: ContentType;
  state: string;
}

export interface ReadInput {
  uid: string;
  aid: string;
  readTimeLength?: number | null;
  aggreeOrNot?: boolean;
  commentOrNot?: boolean;
  commentDetail?: string | null;
  shareOrNot?: boolean;
}

export interface Read extends ReadInput {
  id: string;
  timestamp: string;
  aggreeOrNot: boolean;
  commentOrNot: boolean;
  shareOrNot: boolean;
}

export interface JoinedRead extends Read {
  user_name: string;
  user_region: Region;
  article_title: string;
  article_category: Category;
}

export interface ReadQuery extends PageQuery {
  uid?: string;
  aid?: string;
}

export interface BeRead {
  id: string;
  timestamp: string;
  aid: string;
  readNum: number;
  readUidList: string[];
  commentNum: number;
  commentUidList: string[];
  agreeNum: number;
  agreeUidList: string[];
  shareNum: number;
  shareUidList: string[];
}

export interface BeReadQuery extends PageQuery {
  aid?: string;
}

export interface PopularRank {
  id: string;
  timestamp: string;
  temporalGranularity: Granularity;
  articleAidList: string[];
}

export interface PopularRankResult {
  rank: PopularRank;
  articles: Article[];
}

export interface BeReadRebuildResult {
  state: string;
  articles: number;
  science_copies_written: number;
}

export interface PopularRankRebuildResult {
  state: string;
  rankings: Record<Granularity, string[]>;
}

export interface TableStats {
  name: string;
  present: boolean;
  rows_estimate: number | null;
  data_bytes: number | null;
  index_bytes: number | null;
}

export interface DbmsSnapshot {
  id: Fragment;
  host: string;
  port: number;
  database?: string;
  status: HealthStatus;
  observed_at: string | null;
  source: string;
  tables: TableStats[];
  workload: { status: string; source?: string; observed_at?: string; values: Record<string, number> | null };
  error_type?: string;
}

export interface ReplicaDigest {
  rows: number;
  sha256: string;
}

export interface RegisteredDbms {
  dbms_id: string;
  host: string;
  port: number;
  role: string;
  state: string;
  registered_at: string;
  updated_at: string;
}

export interface DatabaseMonitoring {
  collected_at: string;
  dbms: DbmsSnapshot[];
  science_article_replica: { status: string; consistent: boolean | null; dbms1: ReplicaDigest | null; dbms2: ReplicaDigest | null; source: string };
  registered_additional_dbms: RegisteredDbms[];
}

export interface StandbyStatus {
  dbms_id: Fragment;
  status: string;
  source_host?: string | null;
  io_running?: string | null;
  sql_running?: string | null;
  seconds_behind_source?: number | null;
  read_only: boolean | null;
  last_io_error?: boolean | null;
  last_sql_error?: boolean | null;
  observed_at: string;
  source: string;
  error_type?: string;
  automatic_failover?: { state: "blocked" | "available"; reason: string };
}

export interface ReconciliationReport {
  mode: "simulation";
  references: number;
  hdfs_files: number;
  missing: string[];
  unreferenced: string[];
  checksum_mismatches: string[];
  without_checksum_record: string[];
  repairable_actions: string[];
  note: string;
}

export interface BulkLoadStatus {
  configured: boolean;
  load_id?: string | null;
  status: "blocked" | "not_started" | "queued" | "running" | "completed" | "failed";
  reason?: string;
  checkpoint: { stage?: string; completed_tables?: string[]; completed_content?: string[] };
  report?: Record<string, unknown> | null;
  error_type?: string | null;
  updated_at?: string;
}

export interface StandbyPromotion {
  dbms_id: Fragment;
  state: string;
  primary_fenced: boolean;
  standby_writable: boolean;
  source_retained: boolean;
  promoted_at: string;
  next_step: string;
}

export type Dbms3Action = "add" | "replicate" | "check" | "remove";

export interface Dbms3Status {
  active: boolean;
  available?: boolean;
  sync_failed?: boolean;
  articles?: number;
  be_read?: number;
}

export interface DbmsExpansion {
  dbms_id: string;
  state: string;
  role: string;
  counts: Record<string, number>;
  article_verification: ReplicaDigest;
  aggregate_verification: ReplicaDigest;
  verified_at: string;
}

export interface DbmsRetirement {
  dbms_id: string;
  dry_run: boolean;
  safe_to_retire: boolean;
  verified_articles: number;
  verified_aggregates: number;
  replica_matches: boolean;
  source_preserved: boolean;
  server_or_volume_deleted: boolean;
  state: string;
  location: { host: string; port: number };
}

export interface HdfsMetrics {
  capacity_total_bytes: number | null;
  capacity_used_bytes: number | null;
  capacity_remaining_bytes: number | null;
  live_datanodes: number | null;
  dead_datanodes: number | null;
  under_replicated_blocks: number | null;
  missing_blocks: number | null;
  pending_replication_blocks: number | null;
  total_blocks: number | null;
  safe_mode: string;
  status: string;
  observed_at: string;
}

export interface HdfsMonitoring {
  status: string;
  source: string;
  observed_at: string;
  metrics: HdfsMetrics | null;
  error_type?: string;
}

export interface MigrationTable {
  table: string;
  source: Fragment;
  destination: Fragment;
  rows: number;
  sha256: string;
  state: string;
}

export interface Migration {
  operation_id: string;
  status: "queued" | "running" | "completed" | "failed";
  stage: string;
  tables: MigrationTable[];
  files: { copied: number; verified: number; bytes: number; total?: number };
  started_at: string;
  updated_at: string;
  completed_at?: string;
  current_table?: string;
  rows_copied?: number;
  source_preserved?: boolean;
  routing_switched?: boolean;
  error_type?: string;
}

export type HealthStatus = "ok" | "unavailable" | "degraded" | "partial" | string;

export interface ReadinessCheck {
  status: HealthStatus;
  live?: number | null;
  expected?: number;
}

export interface Readiness {
  status: HealthStatus;
  checks: {
    dbms1: ReadinessCheck;
    dbms2: ReadinessCheck;
    namenode: ReadinessCheck;
    webhdfs: ReadinessCheck;
    datanodes: ReadinessCheck;
  };
}

export interface ContainerObservation {
  service_id: string | null;
  status: string;
  source: string;
  observed_at: string | null;
  container_id: string | null;
  hostname: string | null;
  state: string | null;
  health: string | null;
  restart_count: number | null;
  cpu_percent: number | null;
  memory_usage_bytes: number | null;
  memory_limit_bytes: number | null;
}

export type ObservationValue = number | string | boolean | null;

export interface ServiceObservation {
  status: HealthStatus;
  source: string;
  observed_at: string | null;
  details: Record<string, ObservationValue>;
}

export interface InfrastructureService {
  service_id: string;
  role: string;
  hostname: string | null;
  health: ServiceObservation;
  container: ContainerObservation;
  metrics: ServiceObservation;
}

export interface ClusterOverview {
  status: HealthStatus;
  collected_at: string;
  services: InfrastructureService[];
}

export interface DataNodeMetrics {
  status: HealthStatus;
  observed_at: string | null;
  capacity_bytes?: number | null;
  used_bytes?: number | null;
  remaining_bytes?: number | null;
}

export interface DataNode {
  name: string;
  address: string;
  state: string;
  available: boolean | null;
  block_count: number | null;
  last_heartbeat_seconds: number | null;
  last_block_report: string | null;
  hadoop_metrics: DataNodeMetrics | null;
  hadoop_metrics_status: string;
  docker: ContainerObservation | null;
}

export interface DataNodeList {
  refreshed_at: string;
  nodes: DataNode[];
  replication_factor: number | null;
  missing_blocks: number | null;
  under_replicated_blocks: number | null;
}

export type ClusterOperationKind = "add" | "decommission" | "recommission";

// "unavailable" is a local status when the backend has lost the operation ID.
export type ClusterOperationStatus = "queued" | "running" | "completed" | "refused" | "failed" | "unavailable";

export interface ClusterOperation {
  operation_id: string;
  operation: ClusterOperationKind;
  node_id: string;
  status: ClusterOperationStatus;
  progress: string;
  started_at: string;
  updated_at: string;
  result: Record<string, string | number | boolean | null> | null;
  error: string | null;
}
