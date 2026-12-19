// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : UserFormModal.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Monday December 07 2026
//
// ===========================================================================

import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useEffect, useState } from "react";

import { Users } from "~/api";
import { Button } from "~/components/Button";
import { Field, FormError } from "~/components/Field";
import { Modal } from "~/components/Modal";
import { DbmsBadge } from "~/components/Placement";
import { REGIONS } from "~/constants/app";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { emptyToNull } from "~/helpers/Format";
import { FRAGMENT_LABELS, REGION_LABELS, userFragment } from "~/helpers/Placement";
import type { CourseUser, CourseUserInput, Region } from "~/types/api";

interface UserFormModalProps {
  open: boolean;
  user?: CourseUser;
  onClose: () => void;
  onSaved?: (user: CourseUser) => void;
}

type Draft = Record<"uid" | "name" | "gender" | "email" | "phone" | "dept" | "grade" | "language" | "role" | "preferTags" | "obtainedCredits", string> & { region: Region };

const emptyDraft: Draft = { uid: "", name: "", gender: "", email: "", phone: "", dept: "", grade: "", language: "", role: "", preferTags: "", obtainedCredits: "", region: "Beijing" };

function toDraft(user?: CourseUser): Draft {
  if (!user) {
    return emptyDraft;
  }
  return {
    uid: user.uid,
    name: user.name,
    gender: user.gender ?? "",
    email: user.email ?? "",
    phone: user.phone ?? "",
    dept: user.dept ?? "",
    grade: user.grade ?? "",
    language: user.language ?? "",
    role: user.role ?? "",
    preferTags: user.preferTags ?? "",
    obtainedCredits: user.obtainedCredits === null || user.obtainedCredits === undefined ? "" : String(user.obtainedCredits),
    region: user.region,
  };
}

function toPayload(draft: Draft): CourseUserInput {
  return {
    uid: draft.uid.trim() || undefined,
    name: draft.name.trim(),
    gender: emptyToNull(draft.gender),
    email: emptyToNull(draft.email),
    phone: emptyToNull(draft.phone),
    dept: emptyToNull(draft.dept),
    grade: emptyToNull(draft.grade),
    language: emptyToNull(draft.language),
    role: emptyToNull(draft.role),
    preferTags: emptyToNull(draft.preferTags),
    obtainedCredits: draft.obtainedCredits.trim() === "" ? null : Number(draft.obtainedCredits),
    region: draft.region,
  };
}

const optionalFields: { key: keyof Draft; label: string; placeholder: string }[] = [
  { key: "gender", label: "Gender", placeholder: "female" },
  { key: "language", label: "Language", placeholder: "en" },
  { key: "email", label: "Email", placeholder: "email42" },
  { key: "phone", label: "Phone", placeholder: "phone42" },
  { key: "dept", label: "Department", placeholder: "dept3" },
  { key: "grade", label: "Grade", placeholder: "grade2" },
  { key: "role", label: "Role", placeholder: "role1" },
  { key: "preferTags", label: "Preferred tags", placeholder: "tags12" },
];

export function UserFormModal({ onClose, onSaved, open, user }: UserFormModalProps) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const isEdit = user !== undefined;
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const fragment = userFragment(draft.region);

  useEffect(() => {
    if (open) {
      setDraft(toDraft(user));
    }
  }, [open, user]);

  const mutation = useMutation({
    mutationFn: () => (isEdit ? Users.update(user.uid, toPayload(draft)) : Users.create(toPayload(draft))),
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ["users"] });
      toast.success(isEdit ? "User updated" : `User ${saved.uid} created`, `Stored on ${FRAGMENT_LABELS[userFragment(saved.region) ?? "dbms1"]}.`);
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
      title={isEdit ? `Edit user ${user.uid}` : "New user"}
      description={isEdit ? "uid and region are placement keys and cannot change." : "The uid is assigned automatically. The region decides which DBMS stores the user and all of their reads."}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="user-form" loading={mutation.isPending}>
            {isEdit ? "Save changes" : "Create user"}
          </Button>
        </>
      }
    >
      <form id="user-form" className="space-y-4" onSubmit={handleSubmit}>
        <div className={`grid gap-4 ${isEdit ? "sm:grid-cols-3" : "sm:grid-cols-2"}`}>
          {isEdit && (
            <Field label="uid" htmlFor="user-uid">
              <input id="user-uid" className="input" disabled value={draft.uid} readOnly />
            </Field>
          )}
          <Field label="Name" htmlFor="user-name" required>
            <input id="user-name" className="input" required maxLength={255} value={draft.name} onChange={(event) => set("name", event.target.value)} />
          </Field>
          <Field label="Region" htmlFor="user-region" required>
            <select id="user-region" className="input" disabled={isEdit} value={draft.region} onChange={(event) => set("region", event.target.value)}>
              {REGIONS.map((region) => (
                <option key={region} value={region}>
                  {REGION_LABELS[region]}
                </option>
              ))}
            </select>
          </Field>
          {optionalFields.map((field) => (
            <Field key={field.key} label={field.label} htmlFor={`user-${field.key}`}>
              <input id={`user-${field.key}`} className="input" placeholder={field.placeholder} value={draft[field.key]} onChange={(event) => set(field.key, event.target.value)} />
            </Field>
          ))}
          <Field label="Obtained credits" htmlFor="user-credits">
            <input id="user-credits" type="number" min={0} className="input" value={draft.obtainedCredits} onChange={(event) => set("obtainedCredits", event.target.value)} />
          </Field>
        </div>
        <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
          <span className="text-xs text-slate-500">Target DBMS</span>
          <DbmsBadge fragment={fragment} />
        </div>
        <FormError message={mutation.error ? errorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}
