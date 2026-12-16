import { useEffect, useState } from "react";
import { ConfirmDialog } from "./Dialog";
import { Spinner } from "./Spinner";
import { createMemo, deleteMemo, listMemos, type Brand, type Memo } from "../lib/api";
import { MemoIcon, PlusIcon, TrashIcon } from "./icons";
import { Button, Card, EmptyState, Field, MemoCardSkeleton, Modal, PageHeader, inputClass } from "./ui";

export function MemosPanel({ canManage, brand }: { canManage: boolean; brand: Brand }) {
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

  if (brand === "Brand B") {
    return (
      <Card>
        <PageHeader title="Memo Board" />
        <EmptyState
          icon={<MemoIcon className="w-5 h-5 text-slate-400" />}
          title="Memos are only available for Brand A"
        />
      </Card>
    );
  }

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteMemo(deleting.doc_id);
      setDeleting(null);
      reload();
    } catch {
      setError("Could not delete memo");
    }
  }

  return (
    <Card>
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

      <div className="mb-4">
        <PageHeader
          title="Memo Board"
          actions={
            canManage && (
              <Button size="sm" onClick={() => setFormOpen(true)} icon={<PlusIcon className="w-3.5 h-3.5" />}>
                New Memo
              </Button>
            )
          }
        />
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {!memos && !error && <MemoCardSkeleton />}
      <div className="space-y-3">
        {memos?.map((m) => (
          <div
            key={m.doc_id}
            className="border border-slate-200 rounded-xl p-4 hover:border-slate-300 hover:shadow-sm transition-all"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3 min-w-0">
                <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center shrink-0 mt-0.5">
                  <MemoIcon className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <h3 className="font-semibold text-slate-900">{m.title}</h3>
                  {m.description && <p className="text-sm text-slate-600 mt-1">{m.description}</p>}
                </div>
              </div>
              {canManage && (
                <button
                  onClick={() => setDeleting(m)}
                  className="text-slate-300 hover:text-red-600 transition-colors shrink-0"
                  title="Delete memo"
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              )}
            </div>
            <div className="flex items-center justify-between mt-3 pl-11 text-xs text-slate-400">
              <span>{m.uploaded_by}</span>
              <a href={m.url} target="_blank" rel="noreferrer" className="text-red-600 hover:underline font-medium">
                {m.filename}
              </a>
            </div>
          </div>
        ))}
        {memos && memos.length === 0 && (
          <EmptyState icon={<MemoIcon className="w-5 h-5 text-slate-400" />} title="No memos posted yet" />
        )}
      </div>
      {hasMore && (
        <div className="flex justify-center mt-4 pt-3 border-t border-slate-100">
          <Button variant="secondary" size="sm" onClick={loadMore} disabled={loadingMore}>
            {loadingMore ? <Spinner size={14} /> : "Load More"}
          </Button>
        </div>
      )}
    </Card>
  );
}

function NewMemoModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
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
        <h3 className="text-base font-bold text-slate-900">New Memo</h3>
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
          <input
            type="file"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className={`${inputClass} py-1.5`}
          />
        </Field>
        <div className="flex gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose} className="flex-1 justify-center">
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
