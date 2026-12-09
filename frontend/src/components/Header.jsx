function BrandMark() {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect
        x="1"
        y="1"
        width="22"
        height="22"
        rx="3"
        fill="#111113"
        stroke="#27272A"
        strokeWidth="1.25"
      />
      <path
        d="M12.5 4.5C9.5 7.2 9.5 9.8 12.2 12C14.8 14.2 14.6 16.8 11.5 19.5"
        stroke="#FAFAFA"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="M7.5 8.5L16.5 6.8"
        stroke="#5EEAD4"
        strokeWidth="1.25"
        strokeLinecap="round"
      />
      <path
        d="M7.5 15.5L16.5 17.2"
        stroke="#5EEAD4"
        strokeWidth="1.25"
        strokeLinecap="round"
      />
    </svg>
  )
}

function StatusPill({ label, dotClass, title }) {
  return (
    <div
      title={title}
      className="flex items-center gap-2 rounded border border-[#27272A] bg-[#111113] px-2.5 py-1"
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dotClass}`} />
      <span className="text-xs font-medium text-[#A1A1AA]">{label}</span>
    </div>
  )
}

export default function Header({ health }) {
  let statusLabel = 'Checking models'
  let dotClass = 'bg-[#A1A1AA]'

  if (health) {
    if (health.mock_mode) {
      statusLabel = 'Demonstration mode'
      dotClass = 'bg-amber-400'
    } else if (health.models_loaded) {
      statusLabel = 'Models loaded'
      dotClass = 'bg-[#5EEAD4]'
    } else {
      statusLabel = 'Models unavailable'
      dotClass = 'bg-red-400'
    }
  }

  let hardwareLabel = 'Checking hardware'
  let hardwareDot = 'bg-[#A1A1AA]'
  let hardwareTitle = 'Checking Arduino connection'
  if (health) {
    if (health.arduino_connected) {
      hardwareLabel = 'Arduino connected'
      hardwareDot = 'bg-[#5EEAD4]'
      hardwareTitle = `Connected on ${health.arduino_port || 'serial'}`
    } else {
      hardwareLabel = 'Arduino offline'
      hardwareDot = 'bg-[#A1A1AA]'
      hardwareTitle = health.arduino_detail || 'Arduino is not connected. Analysis still runs.'
    }
  }

  return (
    <header className="sticky top-0 z-20 border-b border-[#27272A] bg-[#09090B]/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
        <div className="flex items-center gap-3">
          <BrandMark />
          <div className="flex items-baseline gap-2.5">
            <span className="text-sm font-semibold tracking-tight text-[#FAFAFA]">
              Scoliosis Detect
            </span>
            <span className="hidden text-xs text-[#A1A1AA] sm:inline">
              Frontal Radiograph Analysis
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2">
          <StatusPill label={statusLabel} dotClass={dotClass} />
          <StatusPill label={hardwareLabel} dotClass={hardwareDot} title={hardwareTitle} />
        </div>
      </div>
    </header>
  )
}
