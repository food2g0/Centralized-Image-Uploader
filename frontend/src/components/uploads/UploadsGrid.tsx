import { useState } from "react";
import { complianceTagClass, uploadPreviewUrl, type UploadRecord } from "../../lib/api";
import { formatManilaDateTime } from "../../lib/date";
import { isKyc } from "../../lib/transactions";
import { ActionMenu, type ActionMenuItem } from "../ActionMenu";
import { dayLabel } from "../branch/pageParts";
import { ImageIcon } from "../icons";
import { RiskBadge } from "../RiskBadge";
import { Skeleton } from "../ui";

const GRID = "grid grid-cols-2 @min-[520px]:grid-cols-3 @min-[760px]:grid-cols-4 @min-[1100px]:grid-cols-5 gap-3 p-4";
const SHOWN_TAGS = 2;

// The same page of uploads as UploadsTable, as photo cards. Cards show a small
// preview; the full photo downloads only when a card is opened.
export function UploadsGrid({
  items,
  waiting,
  busy,
  openId,
  onOpen,
  selected,
  allSelected,
  onToggle,
  onToggleAll,
  actions,
  showBranch,
}: {
  items: UploadRecord[];
  // Nothing loaded yet: show placeholders.
  waiting: boolean;
  busy: boolean;
  openId: string | null;
  onOpen: (u: UploadRecord) => void;
  selected: Set<string>;
  allSelected: boolean;
  onToggle: (docId: string) => void;
  onToggleAll: () => void;
  actions?: (u: UploadRecord) => ActionMenuItem[];
  showBranch: boolean;
}) {
  // Newest upload first, so a backdated record can sit between two of another
  // day: start a new group whenever the date changes, never reorder.
  const days: { date: string; uploads: UploadRecord[] }[] = [];
  for (const u of items) {
    const last = days[days.length - 1];
    if (last?.date === u.date) last.uploads.push(u);
    else days.push({ date: u.date, uploads: [u] });
  }

  return (
    <div className={`@container transition-opacity ${busy ? "opacity-50" : ""}`} aria-busy={waiting || busy}>
      <label className="flex items-center gap-3 px-5 py-3.5 dense:py-2 bg-slate-100 text-[13px] font-semibold">
        <input
          type="checkbox"
          aria-label="Select all on this page"
          checked={allSelected}
          disabled={items.length === 0}
          onChange={onToggleAll}
          className="block w-4 h-4 accent-red-600"
        />
        Select all
      </label>
      {waiting && (
        <div className={GRID}>
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="rounded-xl border border-slate-200 overflow-hidden">
              <Skeleton className="aspect-[4/3] rounded-none" />
              <div className="p-3 space-y-2">
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-3 w-1/2" />
              </div>
            </div>
          ))}
        </div>
      )}
      {days.map((day) => (
        <section key={day.uploads[0].doc_id}>
          <h2 className="px-5 py-2 dense:py-1 bg-slate-50 border-y border-slate-200 text-[13px] font-semibold">
            {dayLabel(day.date)}
          </h2>
          <div className={GRID}>
            {day.uploads.map((u) => (
              <UploadCard
                key={u.doc_id}
                upload={u}
                isOpen={u.doc_id === openId}
                isSelected={selected.has(u.doc_id)}
                onOpen={() => onOpen(u)}
                onToggle={() => onToggle(u.doc_id)}
                actions={actions?.(u)}
                showBranch={showBranch}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function UploadCard({
  upload: u,
  isOpen,
  isSelected,
  onOpen,
  onToggle,
  actions,
  showBranch,
}: {
  upload: UploadRecord;
  isOpen: boolean;
  isSelected: boolean;
  onOpen: () => void;
  onToggle: () => void;
  actions?: ActionMenuItem[];
  showBranch: boolean;
}) {
  const [image, setImage] = useState<"loading" | "ready" | "failed">("loading");
  const tags = isKyc(u.transaction_type) ? u.compliance_tags ?? [] : [];
  const uploaded = formatManilaDateTime(u.timestamp);

  return (
    <article
      onClick={onOpen}
      className={`relative min-w-0 flex flex-col rounded-xl border bg-white cursor-pointer transition-colors ${
        isOpen
          ? "border-slate-900 ring-2 ring-slate-900"
          : isSelected
            ? "border-red-600 ring-1 ring-red-600"
            : "border-slate-200 hover:border-slate-400"
      }`}
    >
      <button
        type="button"
        aria-label={`View ${u.filename}`}
        aria-pressed={isOpen}
        className="relative block w-full aspect-[4/3] rounded-t-[3px] overflow-hidden bg-slate-100 text-slate-500"
      >
        {image !== "ready" && (
          <span className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 text-xs">
            <ImageIcon className="w-6 h-6" />
            {image === "failed" && "No preview, click to open"}
          </span>
        )}
        {image !== "failed" && (
          <img
            src={uploadPreviewUrl(u.doc_id)}
            alt=""
            loading="lazy"
            decoding="async"
            onLoad={() => setImage("ready")}
            onError={() => setImage("failed")}
            className={`relative w-full h-full object-cover object-top transition-opacity duration-200 ${
              image === "ready" ? "" : "opacity-0"
            }`}
          />
        )}
      </button>

      {/* The whole corner is the target, not just the small box. */}
      <label
        onClick={(e) => e.stopPropagation()}
        className="absolute top-0 left-0 p-2 cursor-pointer"
      >
        <span className="flex p-1.5 rounded-md bg-white border border-slate-200">
          <input
            type="checkbox"
            aria-label={`Select ${u.filename}`}
            checked={isSelected}
            onChange={onToggle}
            className="block w-4 h-4 accent-red-600"
          />
        </span>
      </label>

      <div className="flex-1 flex items-start gap-1 pl-3 pr-1.5 py-2.5 text-sm">
        <div className="flex-1 min-w-0">
          <p className="font-medium truncate" title={u.transaction_type}>
            {u.transaction_type}
          </p>
          {u.customer_transaction_type && (
            <p className="text-xs text-slate-500 truncate">for {u.customer_transaction_type}</p>
          )}
          <p className="text-[13px] text-slate-600 truncate" title={u.filename}>
            {u.filename}
          </p>
          {showBranch && (
            <p className="text-[13px] truncate" title={`${u.branch}, ${u.corporations}`}>
              {u.branch}
            </p>
          )}
          {u.customer_name && (
            <p className="text-[13px] truncate" title={u.customer_name}>
              {u.customer_name}
            </p>
          )}
          {(u.risk_level || tags.length > 0) && (
            <div className="flex flex-wrap items-center gap-1 my-1" title={tags.join(", ") || undefined}>
              {u.risk_level && <RiskBadge level={u.risk_level} />}
              {tags.slice(0, SHOWN_TAGS).map((tag) => (
                <span
                  key={tag}
                  className={`max-w-full truncate text-[11px] font-medium px-1.5 py-0.5 rounded-md ${complianceTagClass(tag)}`}
                >
                  {tag}
                </span>
              ))}
              {tags.length > SHOWN_TAGS && (
                <span className="text-[11px] font-medium text-slate-500">+{tags.length - SHOWN_TAGS} more</span>
              )}
            </div>
          )}
          <p className="text-xs text-slate-500 truncate mt-0.5" title={`${u.uploaded_by}, ${uploaded}`}>
            {u.uploaded_by}
          </p>
          <p className="text-xs text-slate-500 truncate">{uploaded}</p>
        </div>
        {actions && (
          <div onClick={(e) => e.stopPropagation()}>
            <ActionMenu items={actions} />
          </div>
        )}
      </div>
    </article>
  );
}
