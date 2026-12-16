import { AlertIcon, CheckIcon, TrashIcon } from "./icons";
import { Button, Modal } from "./ui";

export function Dialog({
  kind,
  title,
  message,
  onClose,
}: {
  kind: "success" | "error";
  title: string;
  message: string;
  onClose: () => void;
}) {
  const isSuccess = kind === "success";
  return (
    <Modal onClose={onClose}>
      <div className="p-6 flex flex-col items-center text-center">
        <div
          className={`w-12 h-12 rounded-2xl flex items-center justify-center mb-4 ${
            isSuccess ? "bg-green-100 text-green-600" : "bg-red-100 text-red-600"
          }`}
        >
          {isSuccess ? <CheckIcon className="w-6 h-6" /> : <AlertIcon className="w-6 h-6" />}
        </div>
        <h3 className="text-base font-bold text-slate-900 mb-1">{title}</h3>
        <p className="text-sm text-slate-600 mb-5">{message}</p>
        <Button variant={isSuccess ? "primary" : "danger"} onClick={onClose} className="w-full justify-center">
          OK
        </Button>
      </div>
    </Modal>
  );
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel = "Delete",
  onConfirm,
  onCancel,
}: {
  title: string;
  message: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal onClose={onCancel}>
      <div className="p-6 flex flex-col items-center text-center">
        <div className="w-12 h-12 rounded-2xl flex items-center justify-center mb-4 bg-red-100 text-red-600">
          <TrashIcon className="w-6 h-6" />
        </div>
        <h3 className="text-base font-bold text-slate-900 mb-1">{title}</h3>
        <p className="text-sm text-slate-600 mb-5">{message}</p>
        <div className="flex gap-2 w-full">
          <Button variant="secondary" onClick={onCancel} className="flex-1 justify-center">
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm} className="flex-1 justify-center">
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
