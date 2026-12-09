import { useEffect, useState } from 'react'
import Footer from './components/Footer'
import Header from './components/Header'
import ResultsDashboard from './components/ResultsDashboard'
import UploadPanel from './components/UploadPanel'
import { analyzeXray, checkHealth } from './services/api'

export default function App() {
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [health, setHealth] = useState(null)

  useEffect(() => {
    let active = true

    const loadHealth = () => {
      checkHealth()
        .then((data) => {
          if (active) setHealth(data)
        })
        .catch(() => {
          if (active) {
            setHealth({
              status: 'degraded',
              mock_mode: false,
              models_loaded: false,
              inference_available: false,
              arduino_connected: false,
            })
          }
        })
    }

    loadHealth()
    const timer = window.setInterval(loadHealth, 5000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null)
      return undefined
    }

    const objectUrl = URL.createObjectURL(selectedFile)
    setPreviewUrl(objectUrl)

    return () => {
      URL.revokeObjectURL(objectUrl)
    }
  }, [selectedFile])

  const handleFileSelect = (file) => {
    setSelectedFile(file)
    setResult(null)
    setError(null)
  }

  const handleClearFile = () => {
    setSelectedFile(null)
    setResult(null)
    setError(null)
  }

  const handleAnalyze = async () => {
    if (!selectedFile || isAnalyzing) return
    setIsAnalyzing(true)
    setError(null)

    try {
      const prediction = await analyzeXray(selectedFile)
      setResult(prediction)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'An unexpected error occurred during analysis.'
      )
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleReset = () => {
    setSelectedFile(null)
    setResult(null)
    setError(null)
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#09090B] text-[#FAFAFA]">
      <Header health={health} />

      <main className={`relative flex-1 ${result ? 'bg-[#09090B]' : 'bg-arch-grid'}`}>
        {!result && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-arch-radial"
          />
        )}
        <div className="relative z-10 mx-auto w-full max-w-6xl px-6 py-8 sm:py-12">
          {result ? (
            <ResultsDashboard
              result={result}
              imageUrl={previewUrl}
              fileName={selectedFile?.name}
              onReset={handleReset}
            />
          ) : (
            <UploadPanel
              selectedFile={selectedFile}
              previewUrl={previewUrl}
              isAnalyzing={isAnalyzing}
              error={error}
              onFileSelect={handleFileSelect}
              onClearFile={handleClearFile}
              onAnalyze={handleAnalyze}
              onError={setError}
            />
          )}
        </div>
      </main>

      <Footer />
    </div>
  )
}
