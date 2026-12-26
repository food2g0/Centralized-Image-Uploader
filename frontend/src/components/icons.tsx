type IconProps = { className?: string };

function base(path: React.ReactNode, className = "w-4 h-4") {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {path}
    </svg>
  );
}

export function StackIcon({ className = "w-4 h-4 shrink-0" }: IconProps) {
  return base(
    <>
      <path d="M12 2 2 7l10 5 10-5-10-5Z" />
      <path d="m2 17 10 5 10-5" />
      <path d="m2 12 10 5 10-5" />
    </>,
    className
  );
}

export function ListIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01" />, className);
}

export function GridIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <rect x="4" y="4" width="6.5" height="6.5" rx="1" />
      <rect x="13.5" y="4" width="6.5" height="6.5" rx="1" />
      <rect x="4" y="13.5" width="6.5" height="6.5" rx="1" />
      <rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1" />
    </>,
    className
  );
}

export function UploadCloudIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M16 16l-4-4-4 4" />
      <path d="M12 12v9" />
      <path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3" />
    </>,
    className
  );
}

export function DocumentsIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M14 3v4a1 1 0 0 0 1 1h4" />
      <path d="M5 21h14a1 1 0 0 0 1-1V7l-5-5H6a1 1 0 0 0-1 1v17a1 1 0 0 0 1 1Z" />
      <path d="M9 13h6" />
      <path d="M9 17h6" />
    </>,
    className
  );
}

export function MemoIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </>,
    className
  );
}

export function ActivityIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="M22 12h-4l-3 9L9 3l-3 9H2" />, className);
}

export function UsersIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
      <circle cx={9} cy={7} r={4} />
      <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </>,
    className
  );
}

export function AuditIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <circle cx={12} cy={12} r={9} />
      <path d="M12 7v5l3 3" />
    </>,
    className
  );
}

export function LogoutIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <path d="M16 17l5-5-5-5" />
      <path d="M21 12H9" />
    </>,
    className
  );
}

export function PlusIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </>,
    className
  );
}

export function TrashIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M3 6h18" />
      <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0-1 14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2L4 6" />
    </>,
    className
  );
}

export function PencilIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" />, className);
}

export function CheckIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="M20 6 9 17l-5-5" />, className);
}

export function XIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M18 6 6 18" />
      <path d="M6 6l12 12" />
    </>,
    className
  );
}

export function DotsVerticalIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <circle cx="12" cy="5" r="1" fill="currentColor" stroke="none" />
      <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
      <circle cx="12" cy="19" r="1" fill="currentColor" stroke="none" />
    </>,
    className
  );
}

export function SearchIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <circle cx={11} cy={11} r={8} />
      <path d="m21 21-4.3-4.3" />
    </>,
    className
  );
}

export function ChevronLeftIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="m15 18-6-6 6-6" />, className);
}

export function ChevronRightIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="m9 18 6-6-6-6" />, className);
}

export function BuildingIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M6 22V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v18" />
      <path d="M2 22h20" />
      <path d="M9 6h1M14 6h1M9 10h1M14 10h1M9 14h1M14 14h1" />
    </>,
    className
  );
}

export function ShieldIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M12 2 4 5v6c0 5.25 3.4 9.74 8 11 4.6-1.26 8-5.75 8-11V5Z" />
      <path d="m9 12 2 2 4-4" />
    </>,
    className
  );
}

export function DownloadIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M12 15V3" />
      <path d="m7 10 5 5 5-5" />
      <path d="M20 21H4" />
    </>,
    className
  );
}

export function FilterIcon({ className = "w-4 h-4" }: IconProps) {
  return base(<path d="M22 3H2l8 9.46V19l4 2v-8.54L22 3Z" />, className);
}

export function AlertIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </>,
    className
  );
}

export function ImageIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <rect x={3} y={3} width={18} height={18} rx={2} />
      <circle cx={8.5} cy={8.5} r={1.5} />
      <path d="m21 15-5-5L5 21" />
    </>,
    className
  );
}

export function EyeIcon({ className = "w-5 h-5" }: IconProps) {
  return base(
    <>
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8Z" />
      <circle cx={12} cy={12} r={3} />
    </>,
    className
  );
}

export function EyeOffIcon({ className = "w-5 h-5" }: IconProps) {
  return base(
    <>
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
      <path d="M6.61 6.61A18.5 18.5 0 0 0 1 12s4 8 11 8a9.26 9.26 0 0 0 5.39-1.61" />
      <path d="M1 1l22 22" />
    </>,
    className
  );
}

export function TagIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <path d="M12.59 2.59a2 2 0 0 0-1.42-.59H4a2 2 0 0 0-2 2v7.17a2 2 0 0 0 .59 1.42l8.59 8.59a2 2 0 0 0 2.82 0l7.17-7.17a2 2 0 0 0 0-2.82Z" />
      <path d="M7 7h.01" />
    </>,
    className
  );
}

export function CalendarIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <rect x={3} y={4} width={18} height={18} rx={2} />
      <path d="M16 2v4M8 2v4M3 10h18" />
    </>,
    className
  );
}

export function LifeBuoyIcon({ className = "w-4 h-4" }: IconProps) {
  return base(
    <>
      <circle cx={12} cy={12} r={10} />
      <circle cx={12} cy={12} r={4} />
      <path d="m4.93 4.93 4.24 4.24M14.83 14.83l4.24 4.24M14.83 9.17l4.24-4.24M4.93 19.07l4.24-4.24" />
    </>,
    className
  );
}
