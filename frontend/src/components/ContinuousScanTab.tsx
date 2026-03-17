import {useState, useRef, useCallback, useEffect} from 'react';
import {useTranslation} from 'react-i18next';
import type {PartialRead} from '../api';
import {processFrame, mergeReads} from '../api';

interface LockedResult {
  id: string;
  number: string;
  displayNumber: string;
  confidence: number;
  confidenceLabel: 'High' | 'Medium' | 'Low';
  timestamp: number;
}

const EXPECTED_DIGITS = 10;
const LOCK_CONFIDENCE = 0.70;
const DIVERGENCE_THRESHOLD = 6;
const BUFFER_MAX = 60;
const MIN_PARTIALS_FOR_MERGE = 4;

export function ContinuousScanTab() {
  const {t} = useTranslation();

  const [isScanning, setIsScanning] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [currentNumber, setCurrentNumber] = useState('');
  const [currentDisplayNumber, setCurrentDisplayNumber] = useState('');
  const [currentConfidence, setCurrentConfidence] = useState(0);
  const [currentConfidenceLabel, setCurrentConfidenceLabel] = useState<string>('');
  const [results, setResults] = useState<LockedResult[]>([]);
  const [copied, setCopied] = useState(false);

  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const scanningRef = useRef(false);
  const bufferRef = useRef<PartialRead[]>([]);
  const frameCountRef = useRef(0);
  const bestNumberRef = useRef('');
  const bestConfidenceRef = useRef(0);
  const divergenceCountRef = useRef(0);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
  }, []);

  const resetBuffer = useCallback(() => {
    bufferRef.current = [];
    frameCountRef.current = 0;
    bestNumberRef.current = '';
    bestConfidenceRef.current = 0;
    divergenceCountRef.current = 0;
    setCurrentNumber('');
    setCurrentDisplayNumber('');
    setCurrentConfidence(0);
    setCurrentConfidenceLabel('');
  }, []);

  // Keep video srcObject in sync — the element may not exist when the stream starts.
  useEffect(() => {
    if (cameraActive && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [cameraActive]);

  useEffect(() => {
    return () => {
      scanningRef.current = false;
      stopStream();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const captureFrameBlob = useCallback((): Promise<Blob | null> => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.readyState < 2) return Promise.resolve(null);

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    if (!ctx) return Promise.resolve(null);

    ctx.drawImage(video, 0, 0);
    return new Promise((resolve) => {
      canvas.toBlob((blob) => resolve(blob), 'image/jpeg', 0.85);
    });
  }, []);

  const scanLoop = useCallback(async () => {
    while (scanningRef.current) {
      try {
        const blob = await captureFrameBlob();
        if (!scanningRef.current) break;
        if (!blob) {
          await new Promise((r) => setTimeout(r, 300));
          continue;
        }

        // 1. Process frame — get partials from this single image
        const frameResult = await processFrame(blob);
        if (!scanningRef.current) break;
        frameCountRef.current++;

        const newPartials = frameResult.partials;
        if (newPartials.length === 0) {
          await new Promise((r) => setTimeout(r, 500));
          continue;
        }

        // 2. Append to buffer (sliding window)
        bufferRef.current = [...bufferRef.current, ...newPartials].slice(-BUFFER_MAX);

        // 3. Only merge once we have enough partials for a meaningful consensus
        if (bufferRef.current.length < MIN_PARTIALS_FOR_MERGE) {
          await new Promise((r) => setTimeout(r, 500));
          continue;
        }

        const mergeResult = await mergeReads(
          bufferRef.current,
          frameCountRef.current,
        );
        if (!scanningRef.current) break;

        const mergedNumber = mergeResult.final_number;
        const mergedConfidence = mergeResult.confidence;

        // 4. If merge overshot past expected digits, reset and keep scanning
        if (mergedNumber.length > EXPECTED_DIGITS) {
          resetBuffer();
          await new Promise((r) => setTimeout(r, 500));
          continue;
        }

        // 5. Only update display if result is better (longer toward 10, or same length + higher confidence)
        const isBetter =
          mergedNumber.length > bestNumberRef.current.length ||
          (mergedNumber.length === bestNumberRef.current.length &&
            mergedConfidence > bestConfidenceRef.current);

        if (mergedNumber && isBetter) {
          bestNumberRef.current = mergedNumber;
          bestConfidenceRef.current = mergedConfidence;
          setCurrentNumber(mergedNumber);
          setCurrentDisplayNumber(mergeResult.display_number);
          setCurrentConfidence(mergedConfidence);
          setCurrentConfidenceLabel(mergeResult.confidence_label);
        }

        // 6. Divergence detection (new vial) — only once number is nearly complete
        if (bestNumberRef.current && bestNumberRef.current.length >= 8) {
          const best = bestNumberRef.current;
          const anyMatch = newPartials.some((p) => {
            if (p.text.length < 3) return false;
            // Substring match
            if (best.includes(p.text) || p.text.includes(best)) return true;
            // Overlap match: shared suffix/prefix of 3+ chars
            for (let len = 3; len <= Math.min(p.text.length, best.length); len++) {
              if (best.endsWith(p.text.slice(0, len))) return true;
              if (best.startsWith(p.text.slice(-len))) return true;
            }
            return false;
          });
          if (anyMatch) {
            divergenceCountRef.current = 0;
          } else {
            divergenceCountRef.current++;
            if (divergenceCountRef.current >= DIVERGENCE_THRESHOLD) {
              resetBuffer();
              await new Promise((r) => setTimeout(r, 500));
              continue;
            }
          }
        }

        // 7. Lock in when exactly 10 digits and confidence >= 70%
        if (
          bestNumberRef.current.length === EXPECTED_DIGITS &&
          bestConfidenceRef.current >= LOCK_CONFIDENCE
        ) {
          const lockedResult: LockedResult = {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
            number: bestNumberRef.current,
            displayNumber: mergeResult.display_number,
            confidence: bestConfidenceRef.current,
            confidenceLabel: mergeResult.confidence_label,
            timestamp: Date.now(),
          };
          setResults((prev) => [lockedResult, ...prev]);
          resetBuffer();
        }
      } catch {
        // Silently continue on transient errors
      }

      await new Promise((r) => setTimeout(r, 500));
    }
  }, [captureFrameBlob, resetBuffer]);

  const handleStartScanning = useCallback(async () => {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {facingMode: 'environment', width: {ideal: 1280}, height: {ideal: 720}},
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraActive(true);
      setIsScanning(true);
      scanningRef.current = true;
      resetBuffer();
      scanLoop();
    } catch {
      setCameraError(t('continuous.cameraError'));
    }
  }, [t, resetBuffer, scanLoop]);

  const handleStopScanning = useCallback(() => {
    scanningRef.current = false;
    setIsScanning(false);
    setCameraActive(false);
    stopStream();
    resetBuffer();
  }, [stopStream, resetBuffer]);

  const handleDeleteResult = useCallback((id: string) => {
    setResults((prev) => prev.filter((r) => r.id !== id));
  }, []);

  const handleClearAll = useCallback(() => {
    setResults([]);
  }, []);

  const handleCopyAll = useCallback(async () => {
    const text = results.map((r) => r.displayNumber).join('\n');
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }, [results]);

  const confidenceClass = (label: string) => {
    switch (label) {
      case 'High':
        return 'confidence-high';
      case 'Medium':
        return 'confidence-medium';
      default:
        return 'confidence-low';
    }
  };

  return (
    <div className="continuous-scan-tab">
      {cameraError && (
        <div className="error-banner">
          <span>{cameraError}</span>
        </div>
      )}

      {!cameraActive && (
        <div className="camera-idle">
          <p className="camera-instructions-text">{t('continuous.instructions')}</p>
          <button className="btn-primary" onClick={handleStartScanning} type="button">
            {t('continuous.startScanning')}
          </button>
        </div>
      )}

      {cameraActive && (
        <div className="camera-live">
          <div className="camera-preview">
            <video ref={videoRef} autoPlay playsInline muted className="camera-video" />
            <canvas ref={canvasRef} style={{display: 'none'}} />

            {isScanning && (
              <div className="scan-overlay">
                <div className="scan-badge">
                  <span className="scan-dot" />
                  <span>{t('continuous.scanning')}</span>
                </div>
                {currentNumber ? (
                  <div className="scan-result-overlay">
                    <span className="scan-number">{currentDisplayNumber}</span>
                    <span className={`confidence-badge ${confidenceClass(currentConfidenceLabel)}`}>
                      {Math.round(currentConfidence * 100)}%
                    </span>
                  </div>
                ) : (
                  <div className="scan-result-overlay">
                    <span className="scan-no-reads">{t('continuous.noReadsYet')}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="camera-actions">
            <button className="btn-danger" onClick={handleStopScanning} type="button">
              {t('continuous.stopScanning')}
            </button>
          </div>
        </div>
      )}

      <div className="scan-results-section">
        <div className="scan-results-header">
          <h3>{t('continuous.results')} ({results.length})</h3>
          {results.length > 0 && (
            <div className="scan-results-actions">
              <button className="btn-secondary btn-small" onClick={handleCopyAll} type="button">
                {copied ? t('continuous.copied') : t('continuous.copyAll')}
              </button>
              <button className="btn-secondary btn-small" onClick={handleClearAll} type="button">
                {t('continuous.clearAll')}
              </button>
            </div>
          )}
        </div>

        {results.length === 0 ? (
          <p className="scan-no-results">{t('continuous.noResults')}</p>
        ) : (
          <ul className="scan-results-list">
            {results.map((r) => (
              <li key={r.id} className="scan-result-item">
                <span className="scan-result-number">{r.displayNumber}</span>
                <span className={`confidence-badge ${confidenceClass(r.confidenceLabel)}`}>
                  {Math.round(r.confidence * 100)}%
                </span>
                <button
                  className="scan-result-delete"
                  onClick={() => handleDeleteResult(r.id)}
                  type="button"
                  aria-label={t('continuous.delete')}
                >
                  &times;
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
