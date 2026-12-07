// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : ReadFormModal.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useEffect, useState } from "react";

import { Reads } from "~/api";
import { Button } from "~/components/Button";
import { Field, FormError } from "~/components/Field";
import { Modal } from "~/components/Modal";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { emptyToNull } from "~/helpers/Format";
import type { Read } from "~/types/api";

interface ReadFormModalProps {
  open: boolean;
  uid?: string;
  aid?: string;
  onClose: () => void;
  onSaved?: (read: Read) => void;
}

export function ReadFormModal({ aid: presetAid, onClose, onSaved, open, uid: presetUid }: ReadFormModalProps) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [uid, setUid] = useState("");
  const [aid, setAid] = useState("");
  const [length, setLength] = useState("30");
  const [agree, setAgree] = useState(false);
  const [share, setShare] = useState(false);
  const [comment, setComment] = useState("");

  useEffect(() => {
    if (open) {
      setUid(presetUid ?? "");
      setAid(presetAid ?? "");
      setLength("30");
      setAgree(false);
      setShare(false);
      setComment("");
    }
  }, [open, presetAid, presetUid]);

  const mutation = useMutation({
    mutationFn: () =>
      Reads.create({
        uid: uid.trim(),
        aid: aid.trim(),
        readTimeLength: length.trim() === "" ? null : Number(length),
        aggreeOrNot: agree,
        shareOrNot: share,
        commentOrNot: comment.trim() !== "",
        commentDetail: emptyToNull(comment),
      }),
    onSuccess: async (read) => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ["reads"] }), queryClient.invalidateQueries({ queryKey: ["users", "reads"] })]);
      toast.success("Read recorded", "Stored with its user. Rebuild Be-Read and Popular-Rank to include it.");
      onSaved?.(read);
      onClose();
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate();
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Record a read"
      description="A Read is stored on the DBMS of its user's region and is never replicated."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="read-form" loading={mutation.isPending}>
            Record read
          </Button>
        </>
      }
    >
      <form id="read-form" className="space-y-4" onSubmit={handleSubmit}>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="User uid" htmlFor="read-uid" required>
            <input id="read-uid" className="input" required disabled={presetUid !== undefined} value={uid} onChange={(event) => setUid(event.target.value)} />
          </Field>
          <Field label="Article aid" htmlFor="read-aid" required>
            <input id="read-aid" className="input" required disabled={presetAid !== undefined} value={aid} onChange={(event) => setAid(event.target.value)} />
          </Field>
          <Field label="Read time (s)" htmlFor="read-length">
            <input id="read-length" type="number" min={0} className="input" value={length} onChange={(event) => setLength(event.target.value)} />
          </Field>
        </div>
        <div className="flex flex-wrap gap-5 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4 rounded border-slate-300" checked={agree} onChange={(event) => setAgree(event.target.checked)} />
            Agreed
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4 rounded border-slate-300" checked={share} onChange={(event) => setShare(event.target.checked)} />
            Shared
          </label>
        </div>
        <Field label="Comment" htmlFor="read-comment" hint="Leave empty for no comment.">
          <textarea id="read-comment" className="input min-h-[80px]" value={comment} onChange={(event) => setComment(event.target.value)} />
        </Field>
        <FormError message={mutation.error ? errorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
