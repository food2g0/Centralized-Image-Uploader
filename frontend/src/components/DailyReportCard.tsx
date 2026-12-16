import { useState } from "react";
import { downloadDailyReport, type Brand } from "../lib/api";
import { manilaTodayIso } from "../lib/date";
import { Dialog } from "./Dialog";
import { DownloadIcon } from "./icons";
import { Button, Card, inputClass } from "./ui";

export function DailyReportCard({ branch, brand }: { branch: string; brand: Brand }) {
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
