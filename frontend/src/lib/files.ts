export function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(/\.0$/, "")} MB`;
}

export function fileKey(f: File, i: number): string {
  return `${f.name}-${f.size}-${f.lastModified}-${i}`;
}

// Some Windows machines don't have .jfif (and other less-common image
// extensions) mapped to an image/* MIME type in the OS registry, so
// file.type comes back "" for them even though they're real images -
// falls back to the extension so they still get an actual thumbnail
// instead of the generic document icon.
const IMAGE_EXTENSION_RE = /\.(jfif|heic|heif|bmp|tif|tiff|jpg|jpeg|png|gif|webp|avif)$/i;

// The server checks these again (backend/app/file_checks.py) - filtering here
// just tells staff right away instead of after a failed upload.
export const PHOTO_ACCEPT = ".jpg,.jpeg,.jfif,.png,.gif,.bmp,.webp,.tif,.tiff,.heic,.heif,.avif";
export const DOCUMENT_ACCEPT = `${PHOTO_ACCEPT},.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.csv,.txt`;

export function isAccepted(f: File, accept: string): boolean {
  const name = f.name.toLowerCase();
  return accept.split(",").some((ext) => name.endsWith(ext));
}

export function isImageFile(f: File): boolean {
  return f.type.startsWith("image/") || isImageName(f.name);
}

export function isImageName(filename: string): boolean {
  return IMAGE_EXTENSION_RE.test(filename);
}
