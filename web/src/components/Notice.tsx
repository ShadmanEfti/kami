export default function Notice({
  children,
  tone = 'muted',
}: {
  children: string
  tone?: 'muted' | 'error'
}) {
  return (
    <p
      role={tone === 'error' ? 'alert' : undefined}
      className={`m-4 rounded-md px-3 py-2 text-sm ${
        tone === 'error'
          ? 'border border-red-200 bg-red-50 text-red-700'
          : 'text-neutral-500'
      }`}
    >
      {children}
    </p>
  )
}
