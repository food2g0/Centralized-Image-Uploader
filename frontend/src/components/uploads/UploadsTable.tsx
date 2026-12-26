import { Fragment, type ReactNode } from "react";
import { complianceTagClass, type UploadRecord, type UploadsPage } from "../../lib/api";
import { formatManilaDateTime } from "../../lib/date";
import { isKyc } from "../../lib/transactions";
import { ActionMenu, type ActionMenuItem } from "../ActionMenu";
import { dayLabel } from "../branch/pageParts";
import { DocumentsIcon, DownloadIcon, ImageIcon } from "../icons";
import { RiskBadge } from "../RiskBadge";
import type { UploadsView } from "../../lib/useUploadsView";
import { Button, CursorPagination, EmptyState, TableSkeleton } from "../ui";
import { UploadsGrid } from "./UploadsGrid";

// One page of uploads grouped by transaction date, as rows or photo cards. Shared by the admin and
// compliance Branch Uploads pages.
export function UploadsTable({
  view,
  data,
  loading,
  openId,
  onOpen,
  selected,
  onSelect,
  actions,
  showBranch = false,
  emptyHint,
  page,
  canPrev,
  onPrev,
  onNext,
}: {
  view: UploadsView;
  data: UploadsPage | null;
  loading: boolean;
  openId: string | null;
  onOpen: (u: UploadRecord) => void;
  selected: Set<string>;
  onSelect: (selected: Set<string>) => void;
  actions?: (u: UploadRecord) => ActionMenuItem[];
  showBranch?: boolean;
  emptyHint?: string;
  page: number;
  canPrev: boolean;
  onPrev: () => void;
  onNext: () => void;
}) {
  const items = data?.items ?? [];
  const docked = items.some((u) => u.doc_id === openId);
  const allSelected = items.length > 0 && selected.size === items.length;

  // Columns follow the width the list actually has (small monitor, docked
  // viewer, phone), not the window: details without room for their own column
  // move under the file name, so nothing needs sideways scrolling.
  const wide = showBranch ? "hidden @min-[1150px]:table-cell" : "hidden @min-[930px]:table-cell";
  const notWide = showBranch ? "@min-[1150px]:hidden" : "@min-[930px]:hidden";
  const medium = showBranch ? "hidden @min-[660px]:table-cell" : "hidden @min-[545px]:table-cell";
  const narrow = showBranch ? "@min-[660px]:hidden" : "@min-[545px]:hidden";
  // With every column showing, spare width is shared between them instead of
  // all going to the file name. The name still shortens when space is tight:
  // the subtracted width is what the other columns need.
  const fileCell = showBranch
    ? "w-full max-w-0 @min-[1150px]:w-auto @min-[1150px]:max-w-none"
    : "w-full max-w-0 @min-[930px]:w-auto @min-[930px]:max-w-none";
  const fileText = showBranch
    ? "@min-[1150px]:max-w-[clamp(10rem,calc(100cqw-65rem),26rem)]"
    : "@min-[930px]:max-w-[clamp(10rem,calc(100cqw-54rem),26rem)]";
  const actionsCol = docked ? "xl:hidden" : "";
  const columns = 6 + (showBranch ? 1 : 0) + (actions ? 1 : 0);

  function toggle(docId: string) {
    const updated = new Set(selected);
    if (!updated.delete(docId)) updated.add(docId);
    onSelect(updated);
  }

  const toggleAll = () => onSelect(allSelected ? new Set() : new Set(items.map((u) => u.doc_id)));

  return (
    <>
      {view === "grid" ? (
        <UploadsGrid
          items={items}
          waiting={!data}
          busy={loading && !!data}
          openId={openId}
          onOpen={onOpen}
          selected={selected}
          allSelected={allSelected}
          onToggle={toggle}
          onToggleAll={toggleAll}
          actions={actions}
          showBranch={showBranch}
        />
      ) : (
        <div className="@container relative overflow-x-auto overflow-y-hidden" aria-busy={loading}>
          <table
            className={`w-full text-sm transition-opacity [&_td]:px-3 [&_th]:px-3 [&_tr>:first-child]:pl-5 [&_tr>:last-child]:pr-5 dense:[&_tbody_td]:py-1.5 dense:[&_tbody_th]:py-1 [&_td]:whitespace-nowrap [&_th]:whitespace-nowrap ${
              loading && data ? "opacity-50" : ""
            }`}
          >
            <thead>
              <tr className="text-left text-[13px] bg-slate-100 [&>th]:py-3.5 dense:[&>th]:py-2 [&>th]:font-semibold">
                <th className="w-px">
                  <input
                    type="checkbox"
                    aria-label="Select all on this page"
                    checked={allSelected}
                    disabled={items.length === 0}
                    onChange={toggleAll}
                    className="block w-4 h-4 accent-red-600"
                  />
                </th>
                <th className="w-px">
                  <span className="sr-only">Photo</span>
                </th>
                {showBranch && <th className={medium}>Branch</th>}
                <th className={medium}>Type</th>
                <th>
                  <span className={narrow}>Upload</span>
                  <span className={showBranch ? "hidden @min-[660px]:block min-w-40" : "hidden @min-[545px]:block min-w-40"}>
                    File name
                  </span>
                </th>
                <th className={wide}>Customer</th>
                <th className={wide}>Uploaded</th>
                {actions && (
                  <th className={`w-px ${actionsCol}`}>
                    <span className="sr-only">Actions</span>
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {!data && <TableSkeleton columns={columns} />}
              {items.map((u, i) => {
                const isOpen = u.doc_id === openId;
                const tags = isKyc(u.transaction_type) ? u.compliance_tags ?? [] : [];
                const customer = (
                  <>
                    {(u.customer_name || u.risk_level) && (
                      <span className="flex items-center gap-2 min-w-0" title={u.customer_name}>
                        <span className="truncate max-w-60 @min-[930px]:max-w-32 min-[1400px]:@min-[930px]:max-w-44">{u.customer_name}</span>
                        {u.risk_level && <RiskBadge level={u.risk_level} />}
                      </span>
                    )}
                    {tags.length > 0 && (
                      <span className="flex flex-wrap gap-1 mt-1.5 max-w-64">
                        {tags.map((tag) => (
                          <span
                            key={tag}
                            className={`text-[11px] font-medium px-1.5 py-0.5 rounded-md ${complianceTagClass(tag)}`}
                          >
                            {tag}
                          </span>
                        ))}
                      </span>
                    )}
                  </>
                );
                // Newest upload first, so a backdated record can sit between
                // two of another day: start a new day row whenever the date
                // changes, never reorder.
                const newDay = i === 0 || items[i - 1].date !== u.date;
                return (
                  <Fragment key={u.doc_id}>
                    {newDay && (
                      <tr className="bg-slate-50 border-t border-slate-200">
                        <th colSpan={columns} scope="colgroup" className="py-2 text-left text-[13px] font-semibold">
                          {dayLabel(u.date)}
                        </th>
                      </tr>
                    )}
                    <tr
                      onClick={() => onOpen(u)}
                      className={`border-t border-slate-100 cursor-pointer transition-colors ${
                        isOpen ? "bg-slate-100" : "hover:bg-slate-50"
                      }`}
                    >
                      <td className="py-3" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          aria-label={`Select ${u.filename}`}
                          checked={selected.has(u.doc_id)}
                          onChange={() => toggle(u.doc_id)}
                          className="block w-4 h-4 accent-red-600"
                        />
                      </td>
                      <td className="py-2.5">
                        <button
                          type="button"
                          aria-label={`View ${u.filename}`}
                          aria-pressed={isOpen}
                          className={`w-9 h-9 dense:w-8 dense:h-8 rounded-lg flex items-center justify-center transition-colors ${
                            isOpen ? "bg-red-600 text-white" : "bg-slate-100 text-slate-500"
                          }`}
                        >
                          <ImageIcon className="w-[18px] h-[18px]" />
                        </button>
                      </td>
                      {showBranch && (
                        <td className={`py-3 ${medium}`}>
                          <span className="block truncate max-w-40" title={u.branch}>
                            {u.branch}
                          </span>
                          <span className="block truncate max-w-40 text-xs text-slate-500" title={u.corporations}>
                            {u.corporations}
                          </span>
                        </td>
                      )}
                      <td className={`py-3 ${medium}`}>
                        <span className="block font-medium">{u.transaction_type}</span>
                        {u.customer_transaction_type && (
                          <span className="block text-xs text-slate-500">for {u.customer_transaction_type}</span>
                        )}
                      </td>
                      <td className={`py-3 ${fileCell}`}>
                        <span className={`block truncate font-medium ${narrow}`}>{u.transaction_type}</span>
                        <span className={`block truncate text-slate-600 ${fileText}`} title={u.filename}>
                          {u.filename}
                        </span>
                        <div className={notWide}>{customer}</div>
                        {showBranch && (
                          <span className={`block truncate mt-0.5 text-xs text-slate-500 ${narrow}`}>{u.branch}</span>
                        )}
                        <span
                          className={`block truncate mt-0.5 text-xs text-slate-500 ${notWide}`}
                          title={`${u.uploaded_by}, ${formatManilaDateTime(u.timestamp)}`}
                        >
                          {u.uploaded_by}, {formatManilaDateTime(u.timestamp)}
                        </span>
                      </td>
                      <td className={`py-3 ${wide}`}>
                        {customer}
                      </td>
                      <td className={`py-3 ${wide}`}>
                        <span className="block truncate max-w-32 min-[1400px]:max-w-44" title={u.uploaded_by}>
                          {u.uploaded_by}
                        </span>
                        <span className="block text-xs text-slate-500">{formatManilaDateTime(u.timestamp)}</span>
                      </td>
                      {actions && (
                        <td className={`py-2 text-right ${actionsCol}`} onClick={(e) => e.stopPropagation()}>
                          <ActionMenu items={actions(u)} />
                        </td>
                      )}
                    </tr>
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && items.length === 0 && (
        <EmptyState
          icon={<DocumentsIcon className="w-5 h-5 text-slate-500" />}
          title="No uploads found"
          description={emptyHint}
        />
      )}
      {data && (
        <div className="px-5 pb-3.5 dense:pb-2.5 empty:hidden [&>div]:mt-0 border-t border-slate-200 [&>div]:border-0">
          <CursorPagination
            page={page}
            canPrev={canPrev}
            hasMore={data.has_more}
            loading={loading}
            onPrev={onPrev}
            onNext={onNext}
          />
        </div>
      )}
    </>
  );
}

// Stays in reach at the bottom of the list while anything is selected.
export function SelectionBar({
  count,
  downloading,
  progress,
  onClear,
  onDownload,
}: {
  count: number;
  downloading: boolean;
  progress: number | null;
  onClear: () => void;
  onDownload: () => void;
}): ReactNode {
  if (count === 0) return null;
  return (
    <div className="sticky bottom-4 z-10 mt-4 flex items-center gap-2 rounded-2xl bg-slate-900 text-white pl-5 pr-2.5 py-2.5 text-sm">
      <span className="flex-1 font-medium">{count} selected</span>
      <button
        type="button"
        onClick={onClear}
        className="px-3 h-10 rounded-lg font-medium text-slate-300 hover:text-white"
      >
        Clear
      </button>
      <Button
        variant="outline"
        className="h-10 border-transparent"
        icon={<DownloadIcon className="w-4 h-4" />}
        loading={downloading}
        onClick={onDownload}
      >
        {downloading ? (progress ? `Downloading ${progress}%` : "Preparing...") : "Download"}
      </Button>
    </div>
  );
}
