import { useEffect, useState, type ReactNode } from "react";
import { COMPLIANCE_TAG_OPTIONS, complianceTagClass, type ComplianceTag, type UploadRecord } from "../../lib/api";
import { formatManilaDateTime } from "../../lib/date";
import { isKyc } from "../../lib/transactions";
import { Labeled, controlClass, dayLabel } from "../branch/pageParts";
import { ChevronLeftIcon, ChevronRightIcon, XIcon } from "../icons";
import { RiskBadge } from "../RiskBadge";
import { Spinner } from "../Spinner";
import { Button, IconButton } from "../ui";

export interface UploadEdit {
  filename: string;
  date: string;
}

export function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[7.5rem_1fr] gap-3 py-2">
      <dt className="text-slate-500">{label}</dt>
      <dd className="min-w-0 break-words text-slate-900">{children}</dd>
    </div>
  );
}

// The photo and details of one upload: beside the list on wide screens, over
// it on smaller ones. The image is only fetched once a record is opened.
// Render with key={upload.doc_id} so the image state starts fresh per record.
export function UploadViewer({
  upload,
  editing,
  tagging,
  lead,
  noPhoto = false,
  extraDetails,
  missingPhoto = "This photo could not be loaded.",
  keysDisabled = false,
  heightClass = "xl:h-[calc(100dvh-14.5rem)] dense:xl:h-[calc(100dvh-11.5rem)]",
  onClose,
  onPrev,
  onNext,
}: {
  // Head Office documents have no branch or transaction date.
  upload: Omit<UploadRecord, "timestamp" | "branch" | "date"> & { timestamp?: string; branch?: string; date?: string };
  // Admins can correct the file name and date; compliance can set tags.
  editing?: {
    edit: UploadEdit | null;
    saving: boolean;
    onChange: (edit: UploadEdit) => void;
    onStart: () => void;
    onCancel: () => void;
    onSave: () => void;
  };
  tagging?: { saving: boolean; onToggle: (tag: ComplianceTag) => void };
  // Shown right under the photo in place of the buttons.
  lead?: ReactNode;
  // Deleted records: only their details are left.
  noPhoto?: boolean;
  extraDetails?: ReactNode;
  missingPhoto?: string;
  keysDisabled?: boolean;
  heightClass?: string;
  onClose: () => void;
  onPrev?: () => void;
  onNext?: () => void;
}) {
  const [image, setImage] = useState<"loading" | "ready" | "failed">(upload.image_url ? "loading" : "failed");
  const [zoomed, setZoomed] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (keysDisabled) return;
      if (e.key === "Escape") {
        if (zoomed) setZoomed(false);
        else onClose();
        return;
      }
      if (zoomed || (e.target as HTMLElement).closest?.("input, select, textarea")) return;
      const go = e.key === "ArrowUp" || e.key === "ArrowLeft" ? onPrev : e.key === "ArrowDown" || e.key === "ArrowRight" ? onNext : undefined;
      if (go) {
        e.preventDefault();
        go();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const edit = editing?.edit;
  const kyc = isKyc(upload.transaction_type);
  const tags = kyc ? upload.compliance_tags ?? [] : [];

  return (
    <>
      <div className="xl:hidden fixed inset-0 z-30 bg-slate-950/50" onClick={onClose} />
      <section
        aria-label="Upload details"
        className={`fixed inset-y-0 right-0 z-40 w-full sm:w-104 xl:sticky xl:top-6 xl:z-0 xl:self-start shrink-0 bg-white sm:border-l xl:border border-slate-200 xl:rounded-2xl overflow-hidden flex flex-col ${
          noPhoto
            ? "xl:max-h-[calc(100dvh-3rem)]"
            : `xl:min-h-120 xl:short:h-[calc(100dvh-3rem)]! xl:short:min-h-0 ${heightClass}`
        }`}
      >
        <div className="flex items-center gap-1 pl-5 pr-3 py-3 dense:py-2">
          <h2 className="flex-1 min-w-0 font-semibold truncate" title={upload.transaction_type}>
            {upload.transaction_type}
          </h2>
          <IconButton
            label="Previous upload"
            icon={<ChevronLeftIcon />}
            onClick={onPrev}
            disabled={!onPrev}
            className="text-slate-700 disabled:opacity-30"
          />
          <IconButton
            label="Next upload"
            icon={<ChevronRightIcon />}
            onClick={onNext}
            disabled={!onNext}
            className="text-slate-700 disabled:opacity-30"
          />
          <IconButton label="Close details" icon={<XIcon />} onClick={onClose} className="text-slate-700" />
        </div>

        {!noPhoto && (
          <div className="relative flex-1 min-h-48 bg-ground flex items-center justify-center text-white">
            {image === "loading" && <Spinner size={28} />}
            {image === "failed" && <p className="px-6 text-center text-sm text-slate-300">{missingPhoto}</p>}
            {image !== "failed" && (
              <button
                type="button"
                aria-label="Enlarge photo"
                onClick={() => setZoomed(true)}
                className={`absolute inset-0 p-3 cursor-zoom-in ${image === "ready" ? "" : "invisible"}`}
              >
                <img
                  src={upload.image_url}
                  alt={upload.filename}
                  onLoad={() => setImage("ready")}
                  onError={() => setImage("failed")}
                  className="w-full h-full object-contain"
                />
              </button>
            )}
          </div>
        )}

        {editing && edit ? (
          <form
            className="p-5 space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              editing.onSave();
            }}
          >
            <Labeled label="File name">
              <input
                autoFocus
                value={edit.filename}
                onChange={(e) => editing.onChange({ ...edit, filename: e.target.value })}
                disabled={editing.saving}
                className={controlClass}
              />
            </Labeled>
            <Labeled label="Transaction date">
              <input
                type="date"
                value={edit.date}
                onChange={(e) => editing.onChange({ ...edit, date: e.target.value })}
                disabled={editing.saving}
                className={controlClass}
              />
            </Labeled>
            <div className="flex gap-2.5">
              <Button
                type="submit"
                variant="danger"
                loading={editing.saving}
                disabled={!edit.filename.trim() || !edit.date}
                className="flex-1 h-11 dense:h-9"
              >
                Save changes
              </Button>
              <Button type="button" variant="outline" onClick={editing.onCancel} disabled={editing.saving} className="h-11 dense:h-9">
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <>
            {lead ?? (
              <div className="flex gap-2.5 px-5 py-4 dense:py-3 border-b border-slate-200">
                {editing && (
                  <Button variant="outline" onClick={editing.onStart} className="flex-1 h-11 dense:h-9">
                    Edit details
                  </Button>
                )}
              <Button
                variant="outline"
                onClick={() => window.open(upload.image_url, "_blank", "noreferrer")}
                disabled={!upload.image_url}
                className="flex-1 h-11 dense:h-9"
              >
                Open original
              </Button>
            </div>
            )}
            <div className={`overflow-y-auto ${noPhoto ? "" : "max-h-[46%]"}`}>
              {tagging && kyc && (
                <div role="group" aria-label="Compliance tags" className="px-5 pt-4 pb-1">
                  <p className="text-[13px] font-medium mb-2">Compliance tags</p>
                  <div className="flex flex-wrap gap-1.5">
                    {COMPLIANCE_TAG_OPTIONS.map((tag) => {
                      const active = tags.includes(tag);
                      return (
                        <button
                          key={tag}
                          type="button"
                          aria-pressed={active}
                          disabled={tagging.saving}
                          onClick={() => tagging.onToggle(tag)}
                          className={`text-xs font-medium px-2.5 py-1.5 rounded-md border transition-colors disabled:opacity-60 ${
                            active
                              ? `border-transparent ${complianceTagClass(tag)}`
                              : "border-slate-300 text-slate-700 hover:bg-slate-100"
                          }`}
                        >
                          {tag}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
              <dl className="px-5 py-3 text-[13px]">
                {extraDetails}
                <Detail label="File name">{upload.filename}</Detail>
                {(upload.customer_name || upload.risk_level) && (
                  <Detail label="Customer">
                    <span className="flex flex-wrap items-center gap-2">
                      {upload.customer_name}
                      {upload.risk_level && <RiskBadge level={upload.risk_level} />}
                    </span>
                  </Detail>
                )}
                {upload.customer_transaction_type && (
                  <Detail label="Filed for">{upload.customer_transaction_type}</Detail>
                )}
                {!tagging && tags.length > 0 && (
                  <Detail label="Compliance">
                    <span className="flex flex-wrap gap-1.5">
                      {tags.map((tag) => (
                        <span key={tag} className={`text-xs font-medium px-2 py-0.5 rounded-md ${complianceTagClass(tag)}`}>
                          {tag}
                        </span>
                      ))}
                    </span>
                  </Detail>
                )}
                {upload.date && <Detail label="Transaction date">{dayLabel(upload.date)}</Detail>}
                {upload.timestamp && <Detail label="Date uploaded">{formatManilaDateTime(upload.timestamp)}</Detail>}
                <Detail label="Uploaded by">{upload.uploaded_by}</Detail>
                {upload.branch && <Detail label="Branch">{upload.branch}</Detail>}
                <Detail label="Corporation">{upload.corporations}</Detail>
              </dl>
            </div>
          </>
        )}
      </section>

      {zoomed && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={upload.filename}
          className="fixed inset-0 z-50 bg-slate-950/90 p-4 sm:p-8 flex items-center justify-center cursor-zoom-out"
          onClick={() => setZoomed(false)}
        >
          <img src={upload.image_url} alt={upload.filename} className="w-full h-full object-contain" />
          <button
            type="button"
            autoFocus
            aria-label="Close photo"
            className="absolute top-4 right-4 p-2.5 rounded-lg bg-white text-slate-900"
          >
            <XIcon />
          </button>
        </div>
      )}
    </>
  );
}
