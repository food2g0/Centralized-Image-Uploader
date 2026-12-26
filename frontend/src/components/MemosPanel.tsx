import { useEffect, useState } from "react";
import { ConfirmDialog } from "./Dialog";
import { Spinner } from "./Spinner";
import { createMemo, deleteMemo, listMemos, type Brand, type Memo } from "../lib/api";
import { formatManilaDate } from "../lib/date";
import { DOCUMENT_ACCEPT } from "../lib/files";
import { MemoIcon, PlusIcon, TrashIcon } from "./icons";
import { PAGE_X, PageBand, PageTop } from "./branch/pageParts";
import { FileDropZone } from "./FileDropZone";
import { Button, EmptyState, Field, IconButton, MemoCardSkeleton, Modal, inputClass } from "./ui";

const MAX_FILE_SIZE = 50 * 1024 * 1024;

// The branch page puts its own heading above this, so it asks for the plain list.
export function MemosPanel({
  canManage,
  brand,
  plain = false,
}: {
  canManage: boolean;
  brand: Brand;
  plain?: boolean;
}) {
  const [memos, setMemos] = useState<Memo[] | null>(null);
  const [nextCursor, setNextCursor] = useState<string | undefined>(undefined);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [deleting, setDeleting] = useState<Memo | null>(null);

  function reload() {
    listMemos(brand)
      .then((page) => {
        setMemos(page.items);
        setNextCursor(page.next_cursor);
        setHasMore(page.has_more);
      })
      .catch(() => setError("Could not load memos"));
  }

  function loadMore() {
    if (!hasMore || loadingMore) return;
    setLoadingMore(true);
    listMemos(brand, { cursor: nextCursor })
      .then((page) => {
        setMemos((prev) => [...(prev ?? []), ...page.items]);
        setNextCursor(page.next_cursor);
        setHasMore(page.has_more);
      })
      .catch(() => setError("Could not load more memos"))
      .finally(() => setLoadingMore(false));
  }

  useEffect(() => {
    setMemos(null);
    setNextCursor(undefined);
    setHasMore(false);
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand]);

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteMemo(deleting.doc_id);
      reload();
    } catch {
      setError("Could not delete memo");
    } finally {
      setDeleting(null);
    }
  }

  const available = brand !== "Brand B";
  const list = (
    <div className="bg-white border border-slate-200 rounded-2xl">
      {!available && (
        <EmptyState
          icon={<MemoIcon className="w-5 h-5 text-slate-500" />}
          title="Memos are only available for Brand A"
        />
      )}
      {available && error && (
        <p role="alert" className="p-5 text-sm text-red-600">
          {error}
        </p>
      )}
      {available && !memos && !error && (
        <div className="p-5">
          <MemoCardSkeleton />
        </div>
      )}
      {available && memos?.length === 0 && (
        <EmptyState icon={<MemoIcon className="w-5 h-5 text-slate-500" />} title="No memos posted yet" />
      )}
      {available && !!memos?.length && (
        <ul className="divide-y divide-slate-200">
          {memos.map((m) => (
            <li key={m.doc_id} className="flex items-start gap-3 pl-5 sm:pl-6 pr-4 py-5 dense:py-4">
              <div className="flex-1 min-w-0 grid sm:grid-cols-[130px_minmax(0,1fr)] gap-1 sm:gap-5">
                <span className="text-sm text-slate-500">{m.uploaded_at ? formatManilaDate(m.uploaded_at) : ""}</span>
                <div className="min-w-0">
                  <h3 className="font-semibold text-slate-900 break-words">{m.title}</h3>
                  {m.description && (
                    <p className="text-sm text-slate-600 mt-0.5 max-w-prose break-words">{m.description}</p>
                  )}
                  <p className="text-sm text-slate-500 mt-2 break-words">
                    <a href={m.url} target="_blank" rel="noreferrer" className="text-red-600 font-medium hover:underline">
                      {m.filename}
                    </a>
                    <span className="ml-3">Posted by {m.uploaded_by}</span>
                  </p>
                </div>
              </div>
              {canManage && (
                <IconButton
                  type="button"
                  tone="danger"
                  label={`Delete memo ${m.title}`}
                  icon={<TrashIcon className="w-4 h-4" />}
                  onClick={() => setDeleting(m)}
                  className="shrink-0"
                />
              )}
            </li>
          ))}
        </ul>
      )}
      {available && hasMore && (
        <div className="flex justify-center p-4 border-t border-slate-200">
          <Button variant="outline" size="sm" onClick={loadMore} disabled={loadingMore}>
            {loadingMore ? <Spinner size={14} /> : "Load more"}
          </Button>
        </div>
      )}
    </div>
  );

  if (plain) return list;

  return (
    <div className="pb-8">
      {deleting && (
        <ConfirmDialog
          title="Delete Memo"
          message={`Remove "${deleting.title}"? This cannot be undone.`}
          onConfirm={handleDelete}
          onCancel={() => setDeleting(null)}
        />
      )}
      {formOpen && (
        <NewMemoModal
          onClose={() => setFormOpen(false)}
          onSaved={() => {
            setFormOpen(false);
            reload();
          }}
        />
      )}
      <PageBand>
        <PageTop
          title="Memos"
          actions={
            canManage &&
            available && (
              <Button
                onClick={() => setFormOpen(true)}
                icon={<PlusIcon className="w-4 h-4" />}
                className="h-11 dense:h-9 w-full sm:w-auto"
              >
                New memo
              </Button>
            )
          }
        />
      </PageBand>
      <div className={PAGE_X}>{list}</div>
    </div>
  );
}

function NewMemoModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const file = files[0];
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) {
      setError("Title is required.");
      return;
    }
    if (!file) {
      setError("Please attach a file.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await createMemo({ title: title.trim(), description: description.trim(), file });
      onSaved();
    } catch {
      setError("Could not post memo.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal onClose={onClose}>
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <h3 className="text-base font-semibold text-slate-900">New memo</h3>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <Field label="Title">
          <input value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} />
        </Field>
        <Field label="Description">
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={3}
            className={inputClass}
          />
        </Field>
        <Field label="File">
          {/* A memo has one file: choosing another replaces it. */}
          <FileDropZone
            files={files}
            onChange={(picked) => setFiles(picked.slice(-1))}
            accept={DOCUMENT_ACCEPT}
            maxFileSize={MAX_FILE_SIZE}
          />
        </Field>
        <div className="flex gap-2 pt-1">
          <Button type="button" variant="outline" onClick={onClose} className="flex-1 justify-center">
            Cancel
          </Button>
          <Button type="submit" loading={saving} className="flex-1 justify-center">
            {saving ? "Posting..." : "Post"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
