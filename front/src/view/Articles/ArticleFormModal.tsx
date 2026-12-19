// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : ArticleFormModal.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useEffect, useState } from "react";

import { Articles } from "~/api";
import { Button } from "~/components/Button";
import { Field, FormError } from "~/components/Field";
import { Modal } from "~/components/Modal";
import { PlacementBadges } from "~/components/Placement";
import { CATEGORIES } from "~/constants/app";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { emptyToNull } from "~/helpers/Format";
import { articleFragments } from "~/helpers/Placement";
import type { Article, ArticleInput, Category } from "~/types/api";

interface ArticleFormModalProps {
  open: boolean;
  article?: Article;
  onClose: () => void;
  onSaved?: (article: Article) => void;
}

interface Draft {
  title: string;
  category: Category;
  abstract: string;
  articleTags: string;
  authors: string;
  language: string;
}

const emptyDraft: Draft = { title: "", category: "science", abstract: "", articleTags: "", authors: "", language: "" };

export function ArticleFormModal({ article, onClose, onSaved, open }: ArticleFormModalProps) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const isEdit = article !== undefined;
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const fragments = articleFragments(draft.category);

  useEffect(() => {
    if (open) {
      setDraft(
        article
          ? { title: article.title, category: article.category, abstract: article.abstract ?? "", articleTags: article.articleTags ?? "", authors: article.authors ?? "", language: article.language ?? "" }
          : emptyDraft,
      );
    }
  }, [article, open]);

  const mutation = useMutation({
    mutationFn: () => {
      const payload: ArticleInput = {
        title: draft.title.trim(),
        category: draft.category,
        abstract: emptyToNull(draft.abstract),
        articleTags: emptyToNull(draft.articleTags),
        authors: emptyToNull(draft.authors),
        language: emptyToNull(draft.language),
        text: article?.text ?? null,
        image: article?.image ?? null,
        video: article?.video ?? null,
      };
      return isEdit ? Articles.update(article.aid, { ...payload, aid: article.aid }) : Articles.create(payload);
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ["articles"] });
      toast.success(isEdit ? "Article updated" : `Article ${saved.aid} created`, saved.category === "science" ? "Written to DBMS1 and replicated to DBMS2." : "Written to DBMS2.");
      onSaved?.(saved);
      onClose();
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate();
  };

  const set = (key: keyof Draft, value: string) => setDraft((current) => ({ ...current, [key]: value }));

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={isEdit ? `Edit article ${article.aid}` : "New article"}
      description={isEdit ? "aid and category are placement keys and cannot change. Text, images and video are added from the article page." : "The article ID is assigned automatically. The category decides placement: science is replicated on both DBMS, technology lives on DBMS2."}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="article-form" loading={mutation.isPending}>
            {isEdit ? "Save changes" : "Create article"}
          </Button>
        </>
      }
    >
      <form id="article-form" className="space-y-4" onSubmit={handleSubmit}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Category" htmlFor="article-category" required>
            <select id="article-category" className="input" disabled={isEdit} value={draft.category} onChange={(event) => set("category", event.target.value)}>
              {CATEGORIES.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Language" htmlFor="article-language">
            <input id="article-language" className="input" placeholder="en" value={draft.language} onChange={(event) => set("language", event.target.value)} />
          </Field>
          <Field label="Title" htmlFor="article-title" required className="sm:col-span-2">
            <input id="article-title" className="input" required maxLength={512} value={draft.title} onChange={(event) => set("title", event.target.value)} />
          </Field>
          <Field label="Authors" htmlFor="article-authors">
            <input id="article-authors" className="input" placeholder="author12" value={draft.authors} onChange={(event) => set("authors", event.target.value)} />
          </Field>
          <Field label="Tags" htmlFor="article-tags">
            <input id="article-tags" className="input" placeholder="tags7" value={draft.articleTags} onChange={(event) => set("articleTags", event.target.value)} />
          </Field>
          <Field label="Abstract" htmlFor="article-abstract" className="sm:col-span-2">
            <textarea id="article-abstract" className="input min-h-[90px]" value={draft.abstract} onChange={(event) => set("abstract", event.target.value)} />
          </Field>
        </div>
        <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
          <span className="text-xs text-slate-500">{fragments.length > 1 ? "Replicated on" : "Target DBMS"}</span>
          <PlacementBadges fragments={fragments} />
        </div>
        <FormError message={mutation.error ? errorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
