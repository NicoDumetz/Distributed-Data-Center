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
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { Pencil, Plus, Trash2, UserCog } from "lucide-react";
import type { FormEvent } from "react";
import { useEffect, useState } from "react";

import { Accounts as AccountsApi } from "~/api";
import { Badge } from "~/components/Badge";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { ConfirmDialog } from "~/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "~/components/Feedback";
import { Field, FormError } from "~/components/Field";
import { Modal } from "~/components/Modal";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { RoleBadge } from "~/components/Status";
import type { Column } from "~/components/Table";
import { Table } from "~/components/Table";
import { PAGE_SIZE } from "~/constants/app";
import { queryKeys } from "~/constants/queryKeys";
import { useAuth } from "~/contexts/Auth";
import { useToast } from "~/contexts/Toast";
import { errorMessage } from "~/helpers/Errors";
import { formatDateTime } from "~/helpers/Format";
import type { Account, UserRole, AccountUpdate } from "~/types/api";

const MIN_PASSWORD_LENGTH = 12;

function UserFormModal({ open, user, onClose, onSaved }: { open: boolean; user?: Account; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const isEdit = user !== undefined;
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("RADIOLOGIST");
  const [active, setActive] = useState(true);

  useEffect(() => {
    if (open) {
      setUsername(user?.username ?? "");
      setPassword("");
      setRole(user?.role ?? "RADIOLOGIST");
      setActive(user?.is_active ?? true);
    }
  }, [open, user]);

  const mutation = useMutation({
    mutationFn: () => {
      if (!isEdit) {
        return AccountsApi.create({ username: username.trim(), password, role });
      }
      const changes: AccountUpdate = { role, is_active: active };
      if (password) {
        changes.password = password;
      }
      return AccountsApi.update(user.username, changes);
    },
    onSuccess: () => {
      toast.success(isEdit ? "Account updated" : "Account created");
      onSaved();
      onClose();
    },
  });

  const passwordTooShort = password.length > 0 && password.length < MIN_PASSWORD_LENGTH;

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate();
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={isEdit ? `Edit ${user.username}` : "New account"}
      description="Console logins, separate from the course User table, stored in the accounts table on DBMS1. Passwords are kept only as salted PBKDF2 hashes."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="user-form" loading={mutation.isPending} disabled={passwordTooShort || (!isEdit && password.length === 0)}>
            {isEdit ? "Save changes" : "Create account"}
          </Button>
        </>
      }
    >
      <form id="user-form" className="space-y-4" onSubmit={handleSubmit}>
        <Field label="Username" htmlFor="user-name" required>
          <input id="user-name" className="input" required minLength={3} maxLength={128} disabled={isEdit} value={username} onChange={(event) => setUsername(event.target.value)} />
        </Field>
        <Field
          label={isEdit ? "New password" : "Password"}
          htmlFor="user-password"
          required={!isEdit}
          hint={passwordTooShort ? <span className="text-rose-600">At least {MIN_PASSWORD_LENGTH} characters.</span> : isEdit ? "Leave empty to keep the current password." : `At least ${MIN_PASSWORD_LENGTH} characters.`}
        >
          <input id="user-password" type="password" className="input" autoComplete="new-password" maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} />
        </Field>
        <Field label="Role" htmlFor="user-role">
          <select id="user-role" className="input" value={role} onChange={(event) => setRole(event.target.value as UserRole)}>
            <option value="RADIOLOGIST">Editor · browse and write users, articles and reads</option>
            <option value="ADMIN">Administrator · full access and cluster operations</option>
          </select>
        </Field>
        {isEdit ? (
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" className="h-4 w-4 rounded border-slate-300 text-brand-600" checked={active} onChange={(event) => setActive(event.target.checked)} />
            Account active
          </label>
        ) : null}
        <FormError message={mutation.error ? errorMessage(mutation.error) : null} />
      </form>
    </Modal>
  );
}

export default function AccountsPage() {
  const toast = useToast();
  const { user: currentUser } = useAuth();
  const [offset, setOffset] = useState(0);
  const [form, setForm] = useState<{ open: boolean; user?: Account }>({ open: false });
  const [toDelete, setToDelete] = useState<Account | null>(null);
  const query = { offset, limit: PAGE_SIZE };
  const users = useQuery({ queryKey: queryKeys.accounts(query), queryFn: () => AccountsApi.list(query), placeholderData: keepPreviousData });

  const deletion = useMutation({
    mutationFn: (username: string) => AccountsApi.remove(username),
    onSuccess: () => {
      setToDelete(null);
      toast.success("Account deleted");
      void users.refetch();
    },
    onError: (error) => {
      setToDelete(null);
      toast.error("Deletion refused", errorMessage(error));
    },
  });

  const columns: Column<Account>[] = [
    {
      key: "user",
      header: "Account",
      render: (user) => (
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold uppercase text-slate-600">{user.username.slice(0, 2)}</div>
          <div>
            <p className="font-medium text-slate-900">
              {user.username}
              {user.username === currentUser?.username ? <span className="ml-2 text-xs font-normal text-slate-400">(you)</span> : null}
            </p>
          </div>
        </div>
      ),
    },
    { key: "role", header: "Role", render: (user) => <RoleBadge role={user.role} /> },
    { key: "status", header: "Status", render: (user) => (user.is_active ? <Badge tone="green" dot>Active</Badge> : <Badge dot>Disabled</Badge>) },
    { key: "created", header: "Created", render: (user) => <span className="text-slate-500">{formatDateTime(user.created_at)}</span> },
    { key: "updated", header: "Updated", render: (user) => <span className="text-slate-500">{formatDateTime(user.updated_at)}</span> },
    {
      key: "actions",
      header: "",
      className: "w-px",
      render: (user) => (
        <div className="flex justify-end gap-0.5">
          <Button size="sm" variant="ghost" icon={<Pencil className="h-4 w-4" />} title="Edit account" onClick={() => setForm({ open: true, user })} />
          <Button size="sm" variant="ghost" icon={<Trash2 className="h-4 w-4 text-rose-600" />} title="Delete account" disabled={user.username === currentUser?.username} onClick={() => setToDelete(user)} />
        </div>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="Accounts"
        description="Role-based access: editors browse and write the course data, administrators also rebuild derived tables and operate the cluster. The editor role is stored as RADIOLOGIST by the backend."
        actions={
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setForm({ open: true })}>
            New account
          </Button>
        }
      />
      <Card>
        {users.isPending ? (
          <LoadingState />
        ) : users.isError ? (
          <ErrorState error={users.error} onRetry={() => void users.refetch()} />
        ) : (
          <>
            <Table columns={columns} rows={users.data.items} rowKey={(user) => user.username} empty={<EmptyState icon={<UserCog className="h-5 w-5" />} title="No account" />} />
            <Pagination offset={offset} limit={PAGE_SIZE} total={users.data.total} onChange={setOffset} />
          </>
        )}
      </Card>
      <UserFormModal open={form.open} user={form.user} onClose={() => setForm({ open: false })} onSaved={() => void users.refetch()} />
      <ConfirmDialog
        open={toDelete !== null}
        title="Delete account"
        confirmLabel="Delete account"
        loading={deletion.isPending}
        onClose={() => setToDelete(null)}
        onConfirm={() => toDelete && deletion.mutate(toDelete.username)}
        message={
          <>
            Delete <span className="font-medium text-slate-900">{toDelete?.username}</span>? The backend keeps at least one active administrator.
          </>
        }
      />
    </>
  );
}
