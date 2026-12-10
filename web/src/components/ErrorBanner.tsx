export default function ErrorBanner({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="mx-4 mb-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      {message}
    </div>
  )
}
