import { useState, useRef, useCallback, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import type { ProcessingResult } from '../api';
import { processVideo } from '../api';

interface CameraTabProps {
  onProcessingStart: () => void;
  onProcessingComplete: (result: ProcessingResult) => void;
  onProcessingError: (message: string) => void;
}

type CameraState = 'idle' | 'previewing' | 'recording' | 'review';

export function CameraTab({
  onProcessingStart,
  onProcessingComplete,
  onProcessingError,
}: CameraTabProps) {
  const { t } = useTranslation();
  const [cameraState, setCameraState] = useState<CameraState>('idle');
  const [elapsedTime, setElapsedTime] = useState(0);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [reviewUrl, setReviewUrl] = useState<string | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);
  const reviewVideoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
  }, []);

  const stopTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  // Keep the video element's srcObject in sync with the stream.
  // React may replace the DOM node on re-render, losing the srcObject binding.
  useEffect(() => {
    if (
      (cameraState === 'previewing' || cameraState === 'recording') &&
      videoRef.current &&
      streamRef.current
    ) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [cameraState]);

  // Cleanup on unmount.
  useEffect(() => {
    return () => {
      stopStream();
      stopTimer();
      if (reviewUrl) {
        URL.revokeObjectURL(reviewUrl);
      }
    };
    // Only run cleanup on unmount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleStartCamera = useCallback(async () => {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraState('previewing');
    } catch {
      setCameraError(t('camera.cameraError'));
    }
  }, [t]);

  const handleStartCapture = useCallback(() => {
    if (!streamRef.current) return;

    chunksRef.current = [];
    const mimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9')
      ? 'video/webm;codecs=vp9'
      : 'video/webm';

    const recorder = new MediaRecorder(streamRef.current, { mimeType });
    recorderRef.current = recorder;

    recorder.ondataavailable = (e: BlobEvent) => {
      if (e.data.size > 0) {
        chunksRef.current.push(e.data);
      }
    };

    recorder.onstop = () => {
      const blob = new Blob(chunksRef.current, { type: 'video/webm' });
      setRecordedBlob(blob);
      const url = URL.createObjectURL(blob);
      setReviewUrl(url);
      stopStream();
      setCameraState('review');
    };

    recorder.start(100);
    setElapsedTime(0);
    timerRef.current = window.setInterval(() => {
      setElapsedTime((prev) => prev + 1);
    }, 1000);
    setCameraState('recording');
  }, [stopStream]);

  const handleStopCapture = useCallback(() => {
    stopTimer();
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop();
    }
  }, [stopTimer]);

  const handleRetake = useCallback(() => {
    stopTimer();
    setRecordedBlob(null);
    if (reviewUrl) {
      URL.revokeObjectURL(reviewUrl);
    }
    setReviewUrl(null);
    setElapsedTime(0);
    setCameraState('idle');
  }, [reviewUrl, stopTimer]);

  const handleSendForProcessing = useCallback(async () => {
    if (!recordedBlob) return;
    const file = new File([recordedBlob], 'camera-recording.webm', {
      type: 'video/webm',
    });
    onProcessingStart();
    try {
      const result = await processVideo(file);
      if (result.success) {
        onProcessingComplete(result);
      } else {
        onProcessingError(result.error || t('upload.processingFailed'));
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : t('upload.unexpectedError');
      onProcessingError(message);
    }
  }, [recordedBlob, onProcessingStart, onProcessingComplete, onProcessingError, t]);

  const formatTime = (seconds: number): string => {
    const m = Math.floor(seconds / 60).toString().padStart(2, '0');
    const s = (seconds % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  };

  return (
    <div className="camera-tab">
      {cameraError && (
        <div className="error-banner">
          <span>{cameraError}</span>
        </div>
      )}

      {cameraState === 'idle' && (
        <div className="camera-idle">
          <p className="camera-instructions-text">
            {t('camera.instructions')}
          </p>
          <button
            className="btn-primary"
            onClick={handleStartCamera}
            type="button"
          >
            {t('camera.startCamera')}
          </button>
        </div>
      )}

      {(cameraState === 'previewing' || cameraState === 'recording') && (
        <div className="camera-live">
          <div className="camera-preview">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="camera-video"
            />
            {cameraState === 'recording' && (
              <div className="recording-badge">
                <span className="recording-dot" />
                <span>{t('camera.recording', { time: formatTime(elapsedTime) })}</span>
              </div>
            )}
            {cameraState === 'previewing' && (
              <div className="camera-overlay-instructions">
                <p>{t('camera.placeVial')}</p>
                <p>{t('camera.rotateSlow')}</p>
                <p>{t('camera.keepLabelVisible')}</p>
              </div>
            )}
          </div>

          <div className="camera-actions">
            {cameraState === 'previewing' && (
              <button
                className="btn-primary"
                onClick={handleStartCapture}
                type="button"
              >
                {t('camera.startCapture')}
              </button>
            )}
            {cameraState === 'recording' && (
              <button
                className="btn-danger"
                onClick={handleStopCapture}
                type="button"
              >
                {t('camera.stopCapture')}
              </button>
            )}
          </div>
        </div>
      )}

      {cameraState === 'review' && reviewUrl && (
        <div className="camera-review">
          <h3 className="review-title">{t('camera.reviewRecording')}</h3>
          <div className="video-preview-container">
            <video
              ref={reviewVideoRef}
              src={reviewUrl}
              controls
              className="video-preview"
            />
          </div>
          <div className="camera-actions">
            <button
              className="btn-primary"
              onClick={handleSendForProcessing}
              type="button"
            >
              {t('camera.sendForProcessing')}
            </button>
            <button
              className="btn-secondary"
              onClick={handleRetake}
              type="button"
            >
              {t('camera.retake')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
