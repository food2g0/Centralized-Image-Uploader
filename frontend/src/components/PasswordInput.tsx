import { useState } from "react";
import { EyeIcon, EyeOffIcon } from "./icons";
import { inputClass } from "./ui";

// Plain text password fields everywhere mean typos are invisible until
// after save/submit (a mistyped admin or branch account password just
// silently locks that account out). A show/hide toggle, same pattern
// already used on the login page, lets the person actually check what
// they typed before committing to it.
export function PasswordInput({
  value,
  onChange,
  className = inputClass,
  placeholder,
  autoComplete,
}: {
  value: string;
  onChange: (value: string) => void;
  className?: string;
  placeholder?: string;
  autoComplete?: string;
}) {
  const [visible, setVisible] = useState(false);

  return (
    <div className="relative">
      <input
        type={visible ? "text" : "password"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        className={`${className} pr-10`}
      />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        tabIndex={-1}
        aria-label={visible ? "Hide password" : "Show password"}
        className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-600"
      >
        {visible ? <EyeOffIcon className="w-4 h-4" /> : <EyeIcon className="w-4 h-4" />}
      </button>
    </div>
  );
}
