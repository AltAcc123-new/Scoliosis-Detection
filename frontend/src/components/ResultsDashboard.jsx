import { useState } from 'react'
import {
  AlertTriangle,
  Info,
  Minus,
  Plus,
  RotateCcw,
} from 'lucide-react'

const MIN_ZOOM = 1
const MAX_ZOOM = 3
const ZOOM_STEP = 0.25
const ANGLE_BAR_CAP_DEGREES = 90

function resolveGradcamSrc(gradcamImage) {
  if (!gradcamImage) return null
  if (gradcamImage.startsWith('data:')) return gradcamImage
  return `data:image/png;base64,${gradcamImage}`
}

function hasModelDiscrepancy(classification, maxCobbAngle) {
  return (
    (classification === 'Scoliosis' && maxCobbAngle < 10) ||
    (classification === 'Normal' && maxCobbAngle >= 10)
  )
}

export default function ResultsDashboard({
  result,
  imageUrl,
  fileName,
  onReset,
}) {
  const [zoom, setZoom] = useState(1)

  const confidencePercent = (result.confidence * 100).toFixed(1)
  const maxCobbFormatted = result.max_cobb_angle.toFixed(1)
  const gradcamSrc = resolveGradcamSrc(result.gradcam_image)
  const isScoliosis = result.classification === 'Scoliosis'
  const discrepancy = hasModelDiscrepancy(
    result.classification,
    result.max_cobb_angle
  )

  const handleZoomIn = () =>
    setZoom((prev) => Math.min(MAX_ZOOM, Number((prev + ZOOM_STEP).toFixed(2))))
  const handleZoomOut = () =>
    setZoom((prev) => Math.max(MIN_ZOOM, Number((prev - ZOOM_STEP).toFixed(2))))
  const handleZoomReset = () => setZoom(1)

  return (
    <section className="space-y-5">
      {result.mock && (
        <div
          role="status"
          className="flex items-start gap-3 rounded border border-amber-500/30 bg-amber-950/25 px-4 py-3 text-sm text-amber-200"
        >
          <Info
            className="mt-0.5 h-4 w-4 shrink-0 text-amber-400"
            strokeWidth={1.75}
          />
          <div>
            <p className="font-medium">Demonstration Mode Active</p>
            <p className="mt-0.5 text-xs text-amber-200/80">
              Results below are static demonstration values, not real model
              inference from the uploaded radiograph.
            </p>
          </div>
        </div>
      )}

      {discrepancy && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded border border-amber-500/35 bg-amber-950/20 px-4 py-3 text-sm text-amber-100"
        >
          <AlertTriangle
            className="mt-0.5 h-4 w-4 shrink-0 text-amber-400"
            strokeWidth={1.75}
          />
          <p className="text-xs leading-relaxed text-amber-100/90">
            <span className="font-semibold text-amber-300">
              Inconsistent model results:
            </span>{' '}
            The classifier predicted{' '}
            <span className="font-medium">{result.classification}</span>, while
            the maximum Cobb-angle estimate is{' '}
            <span className="font-medium tabular-nums">
              {maxCobbFormatted}°
            </span>{' '}
            (relative to the 10° scoliosis threshold). Neither output has been
            overridden.
          </p>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#27272A] pb-4">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-[#FAFAFA]">
            Radiograph Analysis
          </h1>
          <p className="mt-0.5 text-xs text-[#A1A1AA]">
            Independent classifier and Cobb-angle regression outputs
          </p>
        </div>

        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-2 rounded border border-[#27272A] bg-[#18181B] px-3.5 py-2 text-xs font-medium text-[#FAFAFA] transition-colors hover:border-[#3F3F46] hover:bg-[#27272A] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4]"
        >
          <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />
          Analyze Another X-ray
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Radiograph Viewer */}
        <div className="flex flex-col rounded border border-[#27272A] bg-[#111113] lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#27272A] px-4 py-3">
            <div className="min-w-0">
              <p className="text-xs font-medium text-[#FAFAFA]">
                Uploaded Radiograph
              </p>
              {fileName && (
                <p
                  className="truncate text-xs text-[#71717A]"
                  title={fileName}
                >
                  {fileName}
                </p>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleZoomOut}
                disabled={zoom <= MIN_ZOOM}
                aria-label="Zoom out radiograph"
                className="inline-flex h-7 w-7 items-center justify-center rounded border border-[#27272A] bg-[#18181B] text-[#FAFAFA] transition-colors hover:border-[#3F3F46] hover:bg-[#27272A] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Minus className="h-3.5 w-3.5" strokeWidth={1.75} />
              </button>
              <span className="w-12 text-center text-xs text-[#A1A1AA] tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={handleZoomIn}
                disabled={zoom >= MAX_ZOOM}
                aria-label="Zoom in radiograph"
                className="inline-flex h-7 w-7 items-center justify-center rounded border border-[#27272A] bg-[#18181B] text-[#FAFAFA] transition-colors hover:border-[#3F3F46] hover:bg-[#27272A] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Plus className="h-3.5 w-3.5" strokeWidth={1.75} />
              </button>
              <button
                type="button"
                onClick={handleZoomReset}
                disabled={zoom === 1}
                className="ml-1 rounded border border-[#27272A] bg-[#18181B] px-2.5 py-1 text-xs text-[#A1A1AA] transition-colors hover:border-[#3F3F46] hover:text-[#FAFAFA] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Reset
              </button>
            </div>
          </div>

          <div className="flex flex-1 items-center justify-center overflow-auto bg-[#050507] p-4 min-h-[380px] sm:min-h-[540px]">
            <div className="flex items-center justify-center">
              <img
                src={imageUrl}
                alt={fileName ? `Uploaded X-ray ${fileName}` : 'Uploaded X-ray'}
                style={{
                  transform: `scale(${zoom})`,
                  transformOrigin: 'center center',
                }}
                className="max-h-[560px] w-auto max-w-full object-contain transition-transform duration-150"
              />
            </div>
          </div>
        </div>

        {/* Right: Analysis Results */}
        <div className="space-y-4 lg:col-span-5">
          {/* 1. Maximum Estimated Cobb Angle */}
          <div className="rounded border border-[#27272A] bg-[#111113] p-6">
            <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
              Maximum Estimated Cobb Angle
            </p>
            <div className="mt-3 flex items-baseline gap-1">
              <span className="text-5xl font-semibold tracking-tight text-[#FAFAFA] tabular-nums">
                {maxCobbFormatted}
              </span>
              <span className="text-2xl font-medium text-[#5EEAD4]">°</span>
            </div>
            <p className="mt-3 text-xs text-[#71717A]">
              Trained on synthetic X-rays; real-world clinical accuracy has not
              been established.
            </p>
          </div>

          {/* 2 & 3. Classification & Model Score */}
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded border border-[#27272A] bg-[#111113] p-5">
              <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
                Classification
              </p>
              <p
                className={`mt-2.5 text-xl font-semibold tracking-tight ${
                  isScoliosis ? 'text-[#FAFAFA]' : 'text-[#5EEAD4]'
                }`}
              >
                {result.classification}
              </p>
            </div>

            <div className="rounded border border-[#27272A] bg-[#111113] p-5">
              <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
                Model Score
              </p>
              <p className="mt-2.5 text-xl font-semibold tracking-tight text-[#FAFAFA] tabular-nums">
                {confidencePercent}%
              </p>
            </div>
          </div>

          {/* 4. Individual Curve-Angle Estimates */}
          <div className="rounded border border-[#27272A] bg-[#111113] p-5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
                Individual Curve Estimates
              </p>
              <span className="text-xs text-[#71717A]">Degrees</span>
            </div>

            <div className="mt-4 space-y-3.5">
              {result.cobb_angles.map((angle, index) => {
                const widthPercent = Math.min(
                  100,
                  Math.max(2, (angle / ANGLE_BAR_CAP_DEGREES) * 100)
                )
                const isMax = angle === result.max_cobb_angle
                return (
                  <div key={index} className="space-y-1.5">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-[#A1A1AA]">Angle {index + 1}</span>
                      <span className="font-medium text-[#FAFAFA] tabular-nums">
                        {angle.toFixed(1)}°
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-sm bg-[#27272A]">
                      <div
                        className={`h-full transition-all ${
                          isMax ? 'bg-[#5EEAD4]' : 'bg-[#52525B]'
                        }`}
                        style={{ width: `${widthPercent}%` }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* 5. Estimated Severity */}
          <div className="rounded border border-[#27272A] bg-[#111113] p-5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
                Estimated Severity
              </p>
              <span className="rounded border border-[#27272A] bg-[#18181B] px-2 py-0.5 text-[11px] text-[#A1A1AA]">
                Angle-derived
              </span>
            </div>
            <p className="mt-2.5 text-base font-medium text-[#FAFAFA]">
              {result.severity}
            </p>
            <p className="mt-1.5 text-xs leading-relaxed text-[#71717A]">
              Derived from the experimental Cobb-angle estimate (&lt;10°,
              10°–25°, 25°–40°, ≥40°), not a separate ML prediction or clinical
              guideline.
            </p>
          </div>

          {/* 6. Optional Grad-CAM Visualization (rendered only when available) */}
          {gradcamSrc && (
            <div className="rounded border border-[#27272A] bg-[#111113] p-5">
              <p className="text-xs font-medium uppercase tracking-wider text-[#A1A1AA]">
                Grad-CAM Visualization
              </p>
              <div className="mt-3 flex items-center justify-center rounded border border-[#27272A] bg-[#050507] p-3">
                <img
                  src={gradcamSrc}
                  alt="Grad-CAM model attention visualization"
                  className="max-h-[300px] w-auto max-w-full object-contain"
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
