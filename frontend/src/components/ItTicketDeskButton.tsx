import { useState } from "react";
import { getItTicketSso } from "../lib/api";
import { LifeBuoyIcon } from "./icons";
import { Button, Modal } from "./ui";

// Self-contained: the sidebar just renders this, no identity props needed -
// the backend derives who you are from the same session cookie every other
// request already uses. Opening the confirmation dialog is also the point
// where the SSO token actually gets minted (not on page load), since it's
// only valid for 60 seconds.
const DEFAULT_CLASS =
  "w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-semibold text-red-400 bg-red-500/10 hover:bg-red-500/20 hover:text-red-300 transition-colors disabled:opacity-50";

export function ItTicketDeskButton({ className = DEFAULT_CLASS }: { className?: string }) {
  const [state, setState] = useState<"idle" | "loading" | { url: string; label: string } | "error">("idle");

  async function startConfirm() {
    setState("loading");
    try {
      const { redirect_url, label } = await getItTicketSso();
      setState({ url: redirect_url, label });
    } catch {
      setState("error");
    }
  }

  function continueToItTicket(url: string) {
    window.open(url, "_blank", "noopener,noreferrer");
    setState("idle");
  }

  return (
    <>
      <button
        onClick={startConfirm}
        disabled={state === "loading"}
        className={className}
      >
        <LifeBuoyIcon className="w-4 h-4 shrink-0" />
        <span data-label>IT Ticket Desk</span>
      </button>

      {typeof state === "object" && (
        <Modal onClose={() => setState("idle")}>
          <div className="p-6 flex flex-col items-center text-center">
            <div className="w-12 h-12 rounded-2xl flex items-center justify-center mb-4 bg-slate-100 text-slate-600">
              <LifeBuoyIcon className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 mb-1">Continue to IT Ticket Desk?</h3>
            <p className="text-sm text-slate-600 mb-5">
              You'll be signed in as <span className="font-semibold">{state.label}</span>.
            </p>
            <div className="flex gap-2 w-full">
              <Button variant="secondary" onClick={() => setState("idle")} className="flex-1 justify-center">
                Cancel
              </Button>
              <Button variant="primary" onClick={() => continueToItTicket(state.url)} className="flex-1 justify-center">
                Continue
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {state === "error" && (
        <Modal onClose={() => setState("idle")}>
          <div className="p-6 flex flex-col items-center text-center">
            <h3 className="text-base font-bold text-slate-900 mb-1">Couldn't open IT Ticket Desk</h3>
            <p className="text-sm text-slate-600 mb-5">Please try again, or contact IT if this keeps happening.</p>
            <Button variant="secondary" onClick={() => setState("idle")} className="w-full justify-center">
              OK
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
