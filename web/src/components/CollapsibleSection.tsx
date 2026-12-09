import { useState, type ReactNode } from 'react'

interface Props {
  title: string
  /** Shown next to the title, e.g. the number of items. */
  count?: number
  defaultOpen?: boolean
  children: ReactNode
}

export default function CollapsibleSection({ title, count, defaultOpen = true, children }: Props) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section className="border-t border-neutral-200">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-4 py-2 text-left text-xs font-semibold uppercase tracking-wide text-neutral-600 hover:bg-neutral-50"
      >
        <span className="w-3 text-neutral-400">{open ? '▾' : '▸'}</span>
        <span>{title}</span>
        {count !== undefined && <span className="font-normal text-neutral-400">({count})</span>}
      </button>
      {open && <div className="px-4 pb-3">{children}</div>}
    </section>
  )
}
