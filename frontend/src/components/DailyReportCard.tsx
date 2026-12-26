import { useState } from "react";
import { downloadDailyReport, type Brand } from "../lib/api";
import { manilaTodayIso } from "../lib/date";
import { Dialog } from "./Dialog";
import { DownloadIcon } from "./icons";
import { Button, Card, inputClass } from "./ui";

// `compact` drops the card and label so it can sit in a page header.
export function DailyReportCard({
  branch,
  brand,
  compact = false,
}: {
  branch: string;
  brand: Brand;
  compact?: boolean;
}) {
  const [date, setDate] = useState(manilaTodayIso);
  const [downloading, setDownloading] = useState(false);
  const [dialog, setDialog] = useState<{ kind: "success" | "error"; title: string; message: string } | null>(
    null
  );

  async function handleDownload() {
    if (!branch) return;
    setDownloading(true);
    try {
      await downloadDailyReport({ branch, date, brand });
    } catch {
      setDialog({
        kind: "error",
        title: "Report Failed",
        message: "Could not generate the daily report. Please try again.",
      });
    } finally {
      setDownloading(false);
    }
  }

  if (compact) {
    return (
      <div className="flex w-full sm:w-auto">
        {dialog && (
          <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
        )}
        <input
          type="date"
          aria-label="Daily report date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className={`${inputClass} h-11 dense:h-9 min-w-0 flex-1 sm:w-40 sm:flex-none bg-white rounded-r-none focus:relative focus:z-10`}
        />
        <Button
          variant="outline"
          onClick={handleDownload}
          disabled={downloading || !branch || !date}
          icon={<DownloadIcon className="w-4 h-4" />}
          className="h-11 dense:h-9 -ml-px rounded-l-none border-slate-300 text-slate-700"
        >
          {downloading ? "Generating..." : "Daily report"}
        </Button>
      </div>
    );
  }

  return (
    <Card className="flex flex-wrap items-end gap-3 !py-4">
      {dialog && (
        <Dialog kind={dialog.kind} title={dialog.title} message={dialog.message} onClose={() => setDialog(null)} />
      )}
      <div>
        <label className="block text-xs font-medium text-slate-500 mb-1">Daily Report Date</label>
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className={`${inputClass} py-1.5`}
        />
      </div>
      <Button onClick={handleDownload} disabled={downloading || !branch} icon={<DownloadIcon className="w-4 h-4" />}>
        {downloading ? "Generating..." : "Download Daily Report"}
      </Button>
    </Card>
  );
}
