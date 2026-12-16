import { Dropdown } from "./Dropdown";

export interface ActionMenuItem {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  tone?: "default" | "danger";
}

export function ActionMenu({ items }: { items: ActionMenuItem[] }) {
  return (
    <Dropdown panelClassName="w-44 py-1">
      {(close) => (
        <>
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              disabled={item.disabled}
              onClick={() => {
                close();
                item.onClick();
              }}
              className={`w-full text-left px-3 py-2 text-sm font-medium transition-colors disabled:opacity-50 ${
                item.tone === "danger" ? "text-red-500 hover:bg-red-50" : "text-slate-700 hover:bg-slate-50"
              }`}
            >
              {item.label}
            </button>
          ))}
        </>
      )}
    </Dropdown>
  );
}
