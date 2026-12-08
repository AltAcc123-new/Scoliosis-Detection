export default function Footer() {
  return (
    <footer className="border-t border-[#27272A] bg-[#09090B]">
      <div className="mx-auto flex max-w-6xl flex-col gap-1.5 px-6 py-5 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-xs text-[#A1A1AA]">
          AI-generated estimates are intended for research and educational use and must not replace professional medical assessment.
        </p>
        <p className="text-xs text-[#71717A]">
          Images are processed in memory and are not stored permanently.
        </p>
      </div>
    </footer>
  )
}
