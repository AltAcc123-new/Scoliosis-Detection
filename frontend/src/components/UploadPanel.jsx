import { useRef, useState } from 'react'
import { AlertCircle, Loader2, RefreshCw, Trash2, Upload } from 'lucide-react'

const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png']
const ALLOWED_MIME_TYPES = ['image/jpeg', 'image/jpg', 'image/png']
const MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function validateFile(file) {
  if (!file) return 'No file selected.'
  const lowerName = file.name.toLowerCase()
  const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext))
  if (!hasValidExt) {
    return 'Unsupported file format. Please select a JPG, JPEG, or PNG image.'
  }
  if (file.type && !ALLOWED_MIME_TYPES.includes(file.type.toLowerCase())) {
    return 'Unsupported media type. Please select a valid JPEG or PNG image.'
  }
  if (file.size === 0) {
    return 'The selected file is empty.'
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return 'File exceeds the 15 MB maximum upload size.'
  }
  return null
}

function CornerCrosshair({ positionClass }) {
  return (
    <span
      aria-hidden="true"
      className={`pointer-events-none absolute select-none font-mono text-xs leading-none text-[#52525B] ${positionClass}`}
    >
      +
    </span>
  )
}

export default function UploadPanel({
  selectedFile,
  previewUrl,
  isAnalyzing,
  error,
  onFileSelect,
  onClearFile,
  onAnalyze,
  onError,
}) {
  const fileInputRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)

  const handleFiles = (fileList) => {
    if (!fileList || fileList.length === 0) return
    const file = fileList[0]
    const validationError = validateFile(file)
    if (validationError) {
      onError(validationError)
      return
    }
    onError(null)
    onFileSelect(file)
  }

  const handleDragOver = (event) => {
    event.preventDefault()
    if (!isAnalyzing) {
      setIsDragging(true)
    }
  }

  const handleDragLeave = (event) => {
    event.preventDefault()
    setIsDragging(false)
  }

  const handleDrop = (event) => {
    event.preventDefault()
    setIsDragging(false)
    if (isAnalyzing) return
    handleFiles(event.dataTransfer.files)
  }

  const handleInputChange = (event) => {
    handleFiles(event.target.files)
    event.target.value = ''
  }

  const openFilePicker = () => {
    if (!isAnalyzing && fileInputRef.current) {
      fileInputRef.current.click()
    }
  }

  return (
    <section className="relative mx-auto max-w-4xl py-4 sm:py-8">
      <div className="mb-8 text-center sm:mb-10">
        <h1 className="text-3xl font-semibold tracking-tight text-[#FAFAFA] sm:text-4xl">
          Spinal analysis, simplified.
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-[#A1A1AA]">
          Upload a frontal, full-spine radiograph (AP or PA view) to run
          automated scoliosis classification and Cobb-angle estimation.
        </p>
      </div>

      <div className="relative border border-[#27272A] bg-[#111113] p-5 sm:p-8">
        <CornerCrosshair positionClass="-left-1.5 -top-1.5" />
        <CornerCrosshair positionClass="-right-1.5 -top-1.5" />
        <CornerCrosshair positionClass="-bottom-1.5 -left-1.5" />
        <CornerCrosshair positionClass="-bottom-1.5 -right-1.5" />

        <input
          ref={fileInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
          onChange={handleInputChange}
          className="hidden"
          aria-label="Upload frontal spinal radiograph"
        />

        {!selectedFile ? (
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={openFilePicker}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                openFilePicker()
              }
            }}
            className={`group flex cursor-pointer flex-col items-center justify-center rounded border border-dashed px-6 py-16 text-center transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] ${
              isDragging
                ? 'border-[#5EEAD4] bg-[#18181B]'
                : 'border-[#27272A] bg-[#09090B]/70 hover:border-[#3F3F46] hover:bg-[#18181B]/60'
            }`}
          >
            <div className="flex h-10 w-10 items-center justify-center rounded border border-[#27272A] bg-[#18181B] text-[#A1A1AA] transition-colors group-hover:border-[#3F3F46] group-hover:text-[#5EEAD4]">
              <Upload className="h-4 w-4" strokeWidth={1.75} />
            </div>

            <p className="mt-4 text-sm font-medium text-[#FAFAFA]">
              Drop a frontal spinal radiograph here, or browse files
            </p>
            <p className="mt-1.5 text-xs text-[#A1A1AA]">
              JPG, JPEG, or PNG · Maximum 15 MB
            </p>

            <span className="mt-6 inline-block rounded border border-[#27272A] bg-[#18181B] px-4 py-2 text-xs font-medium text-[#FAFAFA] transition-colors group-hover:border-[#3F3F46] group-hover:bg-[#27272A]">
              Browse Files
            </span>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#27272A] bg-[#18181B] px-4 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-[#FAFAFA]">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-[#A1A1AA] tabular-nums">
                  {formatFileSize(selectedFile.size)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={openFilePicker}
                  disabled={isAnalyzing}
                  className="inline-flex items-center gap-1.5 rounded border border-[#27272A] bg-[#111113] px-3 py-1.5 text-xs font-medium text-[#FAFAFA] transition-colors hover:border-[#3F3F46] hover:bg-[#27272A] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Replace
                </button>
                <button
                  type="button"
                  onClick={onClearFile}
                  disabled={isAnalyzing}
                  className="inline-flex items-center gap-1.5 rounded border border-[#27272A] bg-[#111113] px-3 py-1.5 text-xs font-medium text-[#A1A1AA] transition-colors hover:border-red-500/40 hover:text-red-300 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#5EEAD4] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Remove
                </button>
              </div>
            </div>

            {previewUrl && (
              <div className="flex justify-center rounded border border-[#27272A] bg-[#050507] p-4">
                <img
                  src={previewUrl}
                  alt={`Preview of ${selectedFile.name}`}
                  className="max-h-[420px] w-auto object-contain"
                />
              </div>
            )}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200"
          >
            <AlertCircle
              className="mt-0.5 h-4 w-4 shrink-0 text-red-400"
              strokeWidth={1.75}
            />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 flex flex-col gap-4 border-t border-[#27272A] pt-5 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs leading-relaxed text-[#71717A]">
            Ensure the image is an uncropped frontal spine X-ray. File
            validation checks image encoding only, not anatomical framing.
          </p>

          <button
            type="button"
            onClick={onAnalyze}
            disabled={!selectedFile || isAnalyzing}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded bg-[#FAFAFA] px-5 py-2.5 text-sm font-medium text-[#09090B] transition-colors hover:bg-[#E4E4E7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#5EEAD4] focus-visible:ring-offset-2 focus-visible:ring-offset-[#111113] disabled:cursor-not-allowed disabled:bg-[#27272A] disabled:text-[#71717A]"
          >
            {isAnalyzing && (
              <Loader2 className="h-4 w-4 animate-spin" strokeWidth={2} />
            )}
            {isAnalyzing ? 'Analyzing X-ray...' : 'Analyze X-ray'}
          </button>
        </div>
      </div>
    </section>
  )
}
