// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, BarChart3, Download, FileText, Film, HardDrive, Image as ImageIcon, Pencil, Plus, UploadCloud } from "lucide-react";
import type { ChangeEvent, ReactNode } from "react";
import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Articles, Derived, Reads } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card, CardBody, CardHeader } from "~/components/Card";
import { EmptyState, ErrorState, LoadingState, Spinner } from "~/components/Feedback";
import { InteractionFlags } from "~/components/Interactions";
import { Modal } from "~/components/Modal";
import { PlacementBadges } from "~/components/Placement";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { VideoPlayer } from "~/components/VideoPlayer";
import { PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useToast } from "~/contexts/Toast";
import { saveBlob } from "~/helpers/Download";
import { errorMessage, errorStatus } from "~/helpers/Errors";
import { formatBytes, formatNumber } from "~/helpers/Format";
import { FRAGMENT_LABELS, articleFragments, courseTimestamp } from "~/helpers/Placement";
import { useArticleBlob, useObjectUrl } from "~/hooks/useArticleContent";
import type { Article, ContentType, Read } from "~/types/api";
import { ArticleFormModal } from "~/view/Articles/ArticleFormModal";
import { ReadFormModal } from "~/view/Reads/ReadFormModal";

function hdfsPath(aid: string, filename: string): string {
  return `/articles/article${aid}/${filename}`;
}

function FileLine({ aid, filename, size, icon }: { aid: string; filename: string; size: number | null; icon: ReactNode }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const download = async () => {
    setBusy(true);
    try {
      saveBlob(await Articles.content(aid, filename), filename);
    } catch (error) {
      toast.error("Download failed", errorMessage(error));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex items-center gap-2 text-xs text-slate-500">
      <span className="text-slate-400">{icon}</span>
      <span className="truncate font-mono" title={hdfsPath(aid, filename)}>
        {hdfsPath(aid, filename)}
      </span>
      {size !== null ? <span className="shrink-0 tabular-nums">{formatBytes(size)}</span> : null}
      <Button size="sm" variant="ghost" className="ml-auto shrink-0" loading={busy} icon={<Download className="h-3.5 w-3.5" />} onClick={() => void download()} aria-label={`Download ${filename}`} />
    </div>
  );
}

function TextContent({ aid, filename }: { aid: string; filename: string }) {
  const blob = useArticleBlob(aid, filename);
  const text = useQuery({ queryKey: [...queryKeys.articleContent(aid, filename), "text"], queryFn: () => (blob.data as Blob).text(), enabled: blob.isSuccess, staleTime: Infinity });
  return (
    <div className="space-y-2">
      <FileLine aid={aid} filename={filename} size={blob.data?.size ?? null} icon={<FileText className="h-3.5 w-3.5" />} />
      {blob.isError ? (
        <ErrorState error={blob.error} onRetry={() => void blob.refetch()} />
      ) : text.data === undefined ? (
        <div className="flex items-center gap-2 py-6 text-sm text-slate-500">
          <Spinner /> Reading from HDFS…
        </div>
      ) : (
        <div className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50/60 p-4 text-sm leading-relaxed text-slate-700">{text.data}</div>
      )}
    </div>
  );
}

function ImageTile({ aid, filename, onOpen }: { aid: string; filename: string; onOpen: (url: string, filename: string) => void }) {
  const blob = useArticleBlob(aid, filename);
  const url = useObjectUrl(blob.data);
  return (
    <figure className="space-y-1.5">
      <button type="button" onClick={() => url && onOpen(url, filename)} className="block aspect-[16/10] w-full overflow-hidden rounded-lg border border-slate-200 bg-slate-100">
        {url ? <img src={url} alt={filename} className="h-full w-full object-cover" /> : <span className="flex h-full items-center justify-center text-xs text-slate-400">{blob.isError ? "Unavailable" : <Spinner />}</span>}
      </button>
      <FileLine aid={aid} filename={filename} size={blob.data?.size ?? null} icon={<ImageIcon className="h-3.5 w-3.5" />} />
    </figure>
  );
}

function VideoContent({ aid, filename }: { aid: string; filename: string }) {
  const [requested, setRequested] = useState(false);
  const blob = useArticleBlob(aid, filename, requested);
  const url = useObjectUrl(blob.data);
  return (
    <div className="space-y-2">
      {url ? (
        <VideoPlayer url={url} filename={filename} />
      ) : (
        <button type="button" onClick={() => setRequested(true)} className="flex aspect-video w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-slate-50 text-sm text-slate-600 hover:bg-slate-100">
          {blob.isFetching ? (
            <>
              <Spinner /> Streaming from HDFS…
            </>
          ) : blob.isError ? (
            errorMessage(blob.error)
          ) : (
            <>
              <Film className="h-4 w-4" /> Load video from HDFS
            </>
          )}
        </button>
      )}
      <FileLine aid={aid} filename={filename} size={blob.data?.size ?? null} icon={<Film className="h-3.5 w-3.5" />} />
    </div>
  );
}

function UploadPanel({ article }: { article: Article }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [type, setType] = useState<ContentType>("image");
  const upload = useMutation({
    mutationFn: (file: File) => Articles.upload(article.aid, type, file),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["articles"] });
      toast.success(`${result.filename} stored in HDFS`, `Reference added to the article on ${articleFragments(article.category).map((fragment) => FRAGMENT_LABELS[fragment]).join(" and ")}.`);
    },
    onError: (error) => toast.error("Upload refused", errorMessage(error)),
  });
  const accept: Record<ContentType, string> = { text: ".txt,text/plain", image: "image/*", video: "video/*,.flv" };

  const handleFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      upload.mutate(file);
    }
  };

  return (
    <Card>
      <CardHeader title="Add content" description="Stored as a file in HDFS" icon={<UploadCloud className="h-4 w-4" />} />
      <CardBody className="space-y-3">
        <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1 text-xs font-medium">
          {(["text", "image", "video"] as ContentType[]).map((item) => (
            <button key={item} type="button" onClick={() => setType(item)} className={item === type ? "rounded-md bg-white py-1.5 text-slate-900 shadow-sm" : "rounded-md py-1.5 text-slate-500 hover:text-slate-900"}>
              {item}
            </button>
          ))}
        </div>
        <Button className="w-full" variant="secondary" loading={upload.isPending} icon={<UploadCloud className="h-4 w-4" />} onClick={() => input.current?.click()}>
          Choose a {type} file
        </Button>
        <input ref={input} type="file" accept={accept[type]} className="hidden" onChange={handleFile} />
        <p className="text-xs text-slate-500">{type === "image" ? "Images are appended to the article's list." : `Replaces the article's ${type} reference.`}</p>
      </CardBody>
    </Card>
  );
}

const readColumns: Column<Read>[] = [
  {
    key: "user",
    header: "User",
    render: (read) => (
      <Link to={`/users/${encodeURIComponent(read.uid)}`} className="font-mono text-sm text-slate-900 hover:text-brand-700">
        uid {read.uid}
      </Link>
    ),
  },
  { key: "when", header: "Read at", render: (read) => <span className="text-slate-600">{courseTimestamp(read.timestamp)}</span> },
  { key: "length", header: "Time", className: "tabular-nums", render: (read) => (read.readTimeLength === null || read.readTimeLength === undefined ? "—" : `${read.readTimeLength} s`) },
  { key: "flags", header: "Interactions", render: (read) => <InteractionFlags read={read} /> },
  { key: "comment", header: "Comment", render: (read) => <span className="text-slate-600">{read.commentDetail || "—"}</span> },
];

function Metric({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="rounded-lg border border-slate-200 px-3 py-2">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-lg font-semibold tabular-nums text-slate-900">{value === null ? "—" : formatNumber(value)}</p>
    </div>
  );
}

export default function ArticleDetail() {
  const { aid = "" } = useParams();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [recording, setRecording] = useState(false);
  const [viewer, setViewer] = useState<{ url: string; filename: string } | null>(null);
  const [offset, setOffset] = useState(0);
  const article = useQuery({ queryKey: queryKeys.article(aid), queryFn: () => Articles.get(aid) });
  const beRead = useQuery({ queryKey: queryKeys.beRead({ aid }), queryFn: () => Derived.beRead({ aid, limit: 1 }), enabled: article.isSuccess, retry: false });
  const readQuery = { aid, offset, limit: PAGE_SIZE };
  const reads = useQuery({ queryKey: queryKeys.reads(readQuery), queryFn: () => Reads.list(readQuery), enabled: article.isSuccess, placeholderData: keepPreviousData });

  if (article.isPending) {
    return <LoadingState />;
  }
  if (article.isError) {
    return <ErrorState error={article.error} onRetry={() => void article.refetch()} />;
  }

  const item = article.data;
  const fragments = articleFragments(item.category);
  const stats = beRead.data?.items[0] ?? null;
  const notComputed = beRead.isError && errorStatus(beRead.error) === 404;

  return (
    <>
      <PageHeader
        eyebrow={
          <button type="button" onClick={() => navigate("/articles")} className="inline-flex items-center gap-1 hover:text-slate-900">
            <ArrowLeft className="h-3.5 w-3.5" /> Articles
          </button>
        }
        title={item.title}
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            <span className="font-mono">aid {item.aid}</span>
            <Badge tone={item.category === "science" ? "violet" : "teal"}>{item.category}</Badge>
            {item.authors ? <span>{item.authors}</span> : null}
            {item.language ? <span>· {item.language}</span> : null}
            <span>· {courseTimestamp(item.timestamp)}</span>
          </span>
        }
        actions={
          <>
            <Button variant="secondary" icon={<Pencil className="h-4 w-4" />} onClick={() => setEditing(true)}>
              Edit
            </Button>
            <Button icon={<Plus className="h-4 w-4" />} onClick={() => setRecording(true)}>
              Record read
            </Button>
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-6">
          {item.abstract || item.articleTags ? (
            <Card>
              <CardBody className="space-y-2 text-sm text-slate-700">
                {item.abstract ? <p>{item.abstract}</p> : null}
                {item.articleTags ? <p className="text-xs text-slate-500">Tags: {item.articleTags}</p> : null}
              </CardBody>
            </Card>
          ) : null}

          <Card>
            <CardHeader title="Text" icon={<FileText className="h-4 w-4" />} />
            <CardBody>{item.text ? <TextContent aid={item.aid} filename={item.text} /> : <p className="text-sm text-slate-500">No text file referenced.</p>}</CardBody>
          </Card>

          <Card>
            <CardHeader title="Images" description={`${item.image?.length ?? 0} file${item.image?.length === 1 ? "" : "s"}`} icon={<ImageIcon className="h-4 w-4" />} />
            <CardBody>
              {item.image && item.image.length > 0 ? (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {item.image.map((filename) => (
                    <ImageTile key={filename} aid={item.aid} filename={filename} onOpen={(url, name) => setViewer({ url, filename: name })} />
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No image referenced.</p>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Video" icon={<Film className="h-4 w-4" />} />
            <CardBody>{item.video ? <VideoContent aid={item.aid} filename={item.video} /> : <p className="text-sm text-slate-500">This article has no video.</p>}</CardBody>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Placement" icon={<HardDrive className="h-4 w-4" />} />
            <CardBody className="space-y-3 text-sm text-slate-600">
              <div className="flex items-center justify-between gap-2">
                <span>Metadata</span>
                <PlacementBadges fragments={fragments} />
              </div>
              <div className="flex items-center justify-between gap-2">
                <span>Be-Read</span>
                <PlacementBadges fragments={fragments} />
              </div>
              <div className="flex items-center justify-between gap-2">
                <span>Files</span>
                <Badge tone="amber">HDFS</Badge>
              </div>
              <p className="border-t border-slate-100 pt-3 font-mono text-xs text-slate-500">/articles/article{item.aid}/</p>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Be-Read" description="Aggregated from every Read fragment" icon={<BarChart3 className="h-4 w-4" />} />
            <CardBody>
              {beRead.isPending ? (
                <Spinner />
              ) : notComputed ? (
                <p className="text-sm text-slate-500">Not computed yet. Rebuild Be-Read from the Popularity page.</p>
              ) : stats ? (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-2">
                    <Metric label="Reads" value={stats.readNum} />
                    <Metric label="Agrees" value={stats.agreeNum} />
                    <Metric label="Comments" value={stats.commentNum} />
                    <Metric label="Shares" value={stats.shareNum} />
                  </div>
                  <p className="text-xs text-slate-500">Computed {courseTimestamp(stats.timestamp)} · {formatNumber(stats.readUidList.length)} distinct readers</p>
                </div>
              ) : (
                <ErrorState error={beRead.error} />
              )}
            </CardBody>
          </Card>

          <UploadPanel article={item} />
        </div>
      </div>

      <Card className="mt-6">
        <CardHeader title="Reads of this article" description="Fan-out over both Read fragments" actions={reads.data ? <span className="text-xs tabular-nums text-slate-500">{formatNumber(reads.data.total)} reads</span> : null} />
        {reads.isPending ? (
          <LoadingState />
        ) : reads.isError ? (
          <ErrorState error={reads.error} onRetry={() => void reads.refetch()} />
        ) : (
          <>
            <Table columns={readColumns} rows={reads.data.items} rowKey={(read) => read.id} empty={<EmptyState title="No read yet" />} />
            <Pagination offset={offset} limit={PAGE_SIZE} total={reads.data.total} onChange={setOffset} />
          </>
        )}
      </Card>

      <Modal open={viewer !== null} onClose={() => setViewer(null)} size="xl" title={viewer?.filename ?? ""} description={viewer ? hdfsPath(item.aid, viewer.filename) : undefined}>
        {viewer ? <img src={viewer.url} alt={viewer.filename} className="mx-auto max-h-[70vh] rounded-lg" /> : null}
      </Modal>
      <ArticleFormModal open={editing} article={item} onClose={() => setEditing(false)} />
      <ReadFormModal open={recording} article={{ id: item.aid, text: item.title }} onClose={() => setRecording(false)} />
    </>
  );
}
