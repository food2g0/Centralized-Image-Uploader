import { useEffect, useState } from "react";
import { DocumentsIcon, ImageIcon, XIcon } from "./icons";

function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function fileKey(f: File, i: number): string {
  return `${f.name}-${f.size}-${f.lastModified}-${i}`;
}

// Some Windows machines don't have .jfif (and other less-common image
// extensions) mapped to an image/* MIME type in the OS registry, so
// file.type comes back "" for them even though they're real images -
// falls back to the extension so they still get an actual thumbnail
// instead of the generic document icon.
const IMAGE_EXTENSION_RE = /\.(jfif|heic|heif|bmp|tif|tiff|jpg|jpeg|png|gif|webp|avif)$/i;

function isImageFile(f: File): boolean {
  return f.type.startsWith("image/") || IMAGE_EXTENSION_RE.test(f.name);
}

// Shared by every upload form (branch, head office) - a real drag-and-drop
// zone (the old version in each page advertised "or drag and drop" but had
// no onDrop handler at all, so dropping a file did nothing). Picks ADD to
// the existing selection rather than replacing it, since that's what makes
// a per-file remove button meaningful - drop a batch, drop a few more,
// remove the one that's wrong, submit the rest. Each image file gets a
// real thumbnail (click to see it full-size) so the person can actually
// confirm it's the right photo before it ever leaves their machine, not
// just a filename they have to trust.
export function FileDropZone({
  files,
  onChange,
  maxFileSize,
  accept,
}: {
  files: File[];
  onChange: (files: File[]) => void;
  maxFileSize?: number;
  accept?: string;
}) {
  const [dragging, setDragging] = useState(false);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [previews, setPreviews] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState<{ url: string; name: string } | null>(null);

  // Local-file previews via object URLs - these never touch the network
  // (unlike LazyThumbnail, which lazy-loads an already-uploaded file from
  // its remote URL), so they're created/revoked as the selection changes
  // rather than on click.
  useEffect(() => {
    const urls: Record<string, string> = {};
    files.forEach((f, i) => {
      if (isImageFile(f)) {
        urls[fileKey(f, i)] = URL.createObjectURL(f);
      }
    });
    setPreviews(urls);
    // Every URL from the previous selection is about to be revoked below -
    // close the lightbox so it never shows a dead blob: URL (e.g. the user
    // removed a file, or added another, while a preview was open).
    setPreview(null);
    return () => {
      Object.values(urls).forEach((u) => URL.revokeObjectURL(u));
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [files]);

  function addFiles(list: FileList | null) {
    if (!list || list.length === 0) return;
    const incoming = Array.from(list);
    const valid: File[] = [];
    const oversized: string[] = [];
    incoming.forEach((f) => {
      if (maxFileSize && f.size > maxFileSize) oversized.push(f.name);
      else valid.push(f);
    });
    setSkipped(oversized);
    if (valid.length > 0) onChange([...files, ...valid]);
  }

  function removeAt(index: number) {
    onChange(files.filter((_, i) => i !== index));
  }

  return (
    <div>
      {preview && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4"
          onClick={() => setPreview(null)}
        >
          <div className="max-w-3xl max-h-[85vh] relative" onClick={(e) => e.stopPropagation()}>
            <img
              src={preview.url}
              alt={preview.name}
              className="max-w-full max-h-[85vh] rounded-xl object-contain shadow-2xl"
            />
            <button
              type="button"
              onClick={() => setPreview(null)}
              className="absolute top-3 right-3 bg-white/95 hover:bg-white text-slate-700 p-1.5 rounded-lg shadow-sm transition-colors"
              aria-label="Close preview"
            >
              <XIcon className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          addFiles(e.dataTransfer.files);
        }}
        className={`flex flex-col items-center justify-center gap-2 border-2 border-dashed rounded-xl px-4 py-6 text-center cursor-pointer transition-colors ${
          dragging ? "border-red-400 bg-red-50/50" : "border-slate-200 hover:border-red-300 hover:bg-red-50/30"
        }`}
      >
        <ImageIcon className="w-6 h-6 text-slate-400" />
        <span className="text-sm text-slate-500">
          <span className="font-semibold text-red-600">Click to choose files</span> or drag and drop
          {files.length > 0 && <span className="text-slate-400"> &middot; {files.length} added</span>}
        </span>
        <input
          type="file"
          multiple
          accept={accept}
          onChange={(e) => {
            addFiles(e.target.files);
            e.target.value = "";
          }}
          className="hidden"
        />
      </label>

      {skipped.length > 0 && (
        <p className="text-xs text-amber-600 mt-1.5">Skipped (too large): {skipped.join(", ")}</p>
      )}

      {files.length > 0 && (
        <ul className="mt-2.5 space-y-1.5">
          {files.map((f, i) => {
            const key = fileKey(f, i);
            const thumb = previews[key];
            return (
              <li
                key={key}
                className="flex items-center gap-3 bg-slate-50 rounded-lg pl-2 pr-2 py-2 text-xs"
              >
                {thumb ? (
                  <button
                    type="button"
                    onClick={() => setPreview({ url: thumb, name: f.name })}
                    className="shrink-0 w-9 h-9 rounded-md overflow-hidden border border-slate-200 hover:border-red-300 transition-colors"
                    aria-label={`Preview ${f.name}`}
                  >
                    <img src={thumb} alt={f.name} className="w-full h-full object-cover" />
                  </button>
                ) : (
                  <span className="shrink-0 w-9 h-9 rounded-md bg-slate-100 text-slate-400 flex items-center justify-center">
                    <DocumentsIcon className="w-4 h-4" />
                  </span>
                )}
                <span className="truncate text-slate-700 flex-1 min-w-0">{f.name}</span>
                <span className="flex items-center gap-2 shrink-0 text-slate-400">
                  {formatFileSize(f.size)}
                  <button
                    type="button"
                    onClick={() => removeAt(i)}
                    className="p-0.5 rounded text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                    aria-label={`Remove ${f.name}`}
                  >
                    <XIcon className="w-3.5 h-3.5" />
                  </button>
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
