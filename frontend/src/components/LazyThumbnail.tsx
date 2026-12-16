import { useState } from "react";
import { Spinner } from "./Spinner";
import { ImageIcon } from "./icons";

// Shows a placeholder icon, not the image, until clicked - the actual image
// bytes are only fetched once the viewer opens (the <img> only mounts then).
export function LazyThumbnail({ src, alt, size = 56 }: { src: string; alt: string; size?: number }) {
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="group shrink-0 rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-center hover:bg-red-50 hover:border-red-200 transition-colors"
        style={{ width: size, height: size }}
        title="Click to view image"
      >
        <ImageIcon className="w-7 h-7 text-slate-400 group-hover:text-red-500 transition-colors" />
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4"
          onClick={() => setOpen(false)}
        >
          <div className="max-w-3xl max-h-[85vh] relative" onClick={(e) => e.stopPropagation()}>
            {!loaded && (
              <div className="flex items-center justify-center h-64 w-64">
                <Spinner size={32} className="text-white" />
              </div>
            )}
            <img
              src={src}
              alt={alt}
              onLoad={() => setLoaded(true)}
              className={`max-w-full max-h-[85vh] rounded-xl object-contain shadow-2xl ${loaded ? "block" : "hidden"}`}
            />
            <a
              href={src}
              target="_blank"
              rel="noreferrer"
              className="absolute top-3 right-3 bg-white/95 hover:bg-white text-slate-700 text-xs font-semibold px-3 py-1.5 rounded-lg shadow-sm transition-colors"
            >
              Open Original
            </a>
          </div>
        </div>
      )}
    </>
  );
}
